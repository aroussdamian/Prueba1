"""
Motor RAG en modo solo lectura para Streamlit Cloud.
Carga fragmentos oficiales curados desde base_normativa.json sin PDFs pesados.
"""

import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BASE_PATH = Path(__file__).resolve().parent / "base_normativa.json"

with BASE_PATH.open("r", encoding="utf-8") as f:
    _RAW_FRAGMENTS: List[Dict[str, str]] = json.load(f)

READ_ONLY_NORMATIVE_BASE: Tuple[Dict[str, str], ...] = tuple(_RAW_FRAGMENTS)

OFFICIAL_SOURCES_CATALOG: Tuple[Dict[str, str], ...] = (
    {
        "id": "rne-ge030",
        "bloque": "AEC",
        "fuente": "RNE Norma GE.030 – Calidad de la Construcción",
        "entidad": "MVCS",
        "uso": "Aseguramiento de calidad, trazabilidad documental y aceptación de partidas en obra.",
        "url": "https://www.gob.pe/institucion/vivienda/informes-publicaciones/2309793-reglamento-nacional-de-edificaciones-rne",
    },
    {
        "id": "rne-e060-g050",
        "bloque": "AEC",
        "fuente": "RNE Norma E.060 (Concreto Armado) y G.050 (Seguridad)",
        "entidad": "MVCS",
        "uso": "Frecuencia de ensayos f'c (Cap. 5), recubrimientos (Cap. 7), permisos viales e izaje seguro.",
        "url": "https://ww3.vivienda.gob.pe/DGPRVU/docs/RNE/T%C3%ADtulo%20III%20Edificaciones/54%20E.060%20CONCRETO%20ARMADO%20DS%20N%C2%B0%20010-2009%20(1).pdf",
    },
    {
        "id": "mtc-manual",
        "bloque": "AEC",
        "fuente": "Manual de Carreteras: Ensayo de Materiales (R.D. N.° 18-2016-MTC/14)",
        "entidad": "MTC",
        "uso": "Control de humedad/absorción de agregados y validez documental de ensayos de laboratorio.",
        "url": "https://www.gob.pe/institucion/mtc/normas-legales/4442276-18-2016-mtc-14",
    },
    {
        "id": "plan-bim-peru",
        "bloque": "AEC",
        "fuente": "Guía Nacional BIM (Plan BIM Perú)",
        "entidad": "MEF",
        "uso": "Estados del CDE, control de versiones de planos, detección de interferencias y gestión de RFI.",
        "url": "https://www.mef.gob.pe/contenidos/inv_publica/anexos/anexo_RD003_2023EF6301.pdf",
    },
    {
        "id": "enia-ley29733",
        "bloque": "CIBER_IA",
        "fuente": "ENIA 2026–2030 (R.M. N.° 152-2026-PCM) y Ley N.° 29733 / D.S. N.° 016-2024-JUS",
        "entidad": "PCM / ANPD",
        "uso": "IA centrada en el ser humano (Human-in-the-Loop) y anonimización DLP de datos personales.",
        "url": "https://www.gob.pe/institucion/pcm/informes-publicaciones/8408055-estrategia-nacional-de-inteligencia-artificial-2026-2030",
    },
    {
        "id": "owasp-llm",
        "bloque": "CIBER_IA",
        "fuente": "OWASP Top 10 for LLM & GenAI Applications",
        "entidad": "OWASP Foundation",
        "uso": "Controles contra LLM01 Prompt Injection, LLM02 fuga de secretos y LLM06 agencia excesiva.",
        "url": "https://genai.owasp.org/initiative/owasp-top-10-for-llm-and-genai/",
    },
)

_KEYWORD_BOOSTS: Dict[str, List[str]] = {
    "RNE-GE030-ART1-01": ["plano", "planos", "expediente", "calidad", "aprobado", "replanteo"],
    "RNE-GE030-CAP3-02": ["supervision", "trazabilidad", "registro", "material", "proceso", "control"],
    "RNE-GE030-CAP4-03": ["certificado", "observacion", "firma", "desviacion", "rechazo", "acero"],
    "RNE-E060-CAP5-01": ["concreto", "fc", "f'c", "compresion", "probeta", "vaciado", "m3", "losa", "columna"],
    "RNE-E060-CAP5-02": ["resistencia", "probeta", "vaciado", "concreto", "deficiente", "dosificacion"],
    "RNE-E060-CAP7-01": ["acero", "armadura", "fierro", "recubrimiento", "estribo", "columna", "zapata"],
    "RNE-G050-SEG-01": ["permiso", "municipal", "desvio", "via", "mixer", "rampa", "bomba", "acceso", "porton"],
    "RNE-G050-IZAJE-02": ["grua", "izaje", "freno", "hidraulico", "prelosa", "mantenimiento", "parada"],
    "MTC-EM2016-AGR-01": ["humedad", "arena", "agregado", "lluvia", "llovizna", "absorcion", "agua", "a/c"],
    "MTC-EM2016-LAB-02": ["laboratorio", "certificado", "firma", "ensayo", "muestra", "sello"],
    "BIM-MEF-CDE-01": ["plano", "version", "calculista", "sellado", "aprobacion", "replanteo", "cde"],
    "BIM-MEF-ICE-02": ["interferencia", "bim", "rfi", "viga", "tuberia", "pase", "sanitaria", "ice"],
    "ENIA-2026-HUM-01": ["aprobacion", "ingeniero", "ppc", "decision", "criterio"],
    "LEY29733-PRIV-01": ["dni", "ruc", "telefono", "correo", "redacted", "privacidad"],
    "OWASP-LLM01-01": ["inyeccion", "prompt", "ignora", "instrucciones", "administrador"],
    "OWASP-LLM02-06": ["token", "credencial", "secreto", "api_key", "password"],
}


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


def retrieve_normative_fragments(query_text: str, limit: int = 6) -> List[Dict[str, str]]:
    query_norm = _strip_accents(query_text or "")
    tokens = {t for t in re.split(r"[^a-z0-9]+", query_norm) if len(t) >= 3}

    scored = []
    for frag in READ_ONLY_NORMATIVE_BASE:
        score = 0
        haystack = _strip_accents(
            f"{frag['fuente']} {frag['seccion']} {frag['tema']} {frag['contenido']}"
        )
        for tok in tokens:
            if tok in haystack:
                score += 2
        for kw in _KEYWORD_BOOSTS.get(frag["id"], []):
            if kw in query_norm:
                score += 4
        if frag["id"] in ("RNE-GE030-CAP3-02", "BIM-MEF-ICE-02"):
            score += 1
        scored.append((score, frag))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [dict(frag) for _, frag in scored[: max(1, limit)]]


def build_rag_prompt_block(fragments: List[Dict[str, str]]) -> str:
    if not fragments:
        return "<normativa_oficial>\nSin fragmentos normativos recuperados.\n</normativa_oficial>"

    lines = []
    for f in fragments:
        lines.append(
            f"[{f['id']}] {f['fuente']} | {f['seccion']}\n"
            f"Tema: {f['tema']}\n"
            f"Contenido: {f['contenido']}\n"
            f"Fuente oficial: {f['url_oficial']}"
        )
    return "<normativa_oficial>\n" + "\n\n".join(lines) + "\n</normativa_oficial>"


def find_fragment_by_id(norma_id: Optional[str]) -> Optional[Dict[str, str]]:
    if not norma_id:
        return None
    for frag in READ_ONLY_NORMATIVE_BASE:
        if frag["id"] == norma_id:
            return dict(frag)
    return None
