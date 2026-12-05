"""Motor RAG en modo solo lectura para ObraLab Guard (Eje Gobernanza)."""

import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BASE_PATH = Path(__file__).resolve().parent / "base_normativa.json"
with BASE_PATH.open("r", encoding="utf-8") as f:
    _RAW_FRAGMENTS: List[Dict[str, str]] = json.load(f)

READ_ONLY_NORMATIVE_BASE: Tuple[Dict[str, str], ...] = tuple(_RAW_FRAGMENTS)

_KEYWORD_BOOSTS: Dict[str, List[str]] = {
    "LCE-VAL-01": ["valorizacion", "avance", "metrado", "pago", "reportado", "ejecutado", "colegio", "porcentaje"],
    "CGR-INFOBRAS-01": ["paralizada", "abandono", "abandonada", "infobras", "contraloria", "trabajadores", "plazo"],
    "LCE-ADIC-02": ["adicional", "presupuesto", "modificacion", "cambio", "ampliacion", "contrato"],
    "RNE-GE030-CAL-01": ["cangrejera", "concreto", "vereda", "sardinel", "calidad", "recepcion", "grava"],
    "RNE-G050-SEG-01": ["zanja", "excavacion", "cono", "senalizacion", "calle", "peaton", "vecinos"],
    "LEY29733-DEN-01": ["denuncia", "veedor", "dni", "telefono", "privacidad", "acta"],
}


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


def retrieve_normative_fragments(query_text: str, limit: int = 5) -> List[Dict[str, str]]:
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
        if frag["id"] == "LEY29733-DEN-01":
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
