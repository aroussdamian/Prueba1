"""
Escudo de Ciberseguridad Documental y Privacidad de IA:
- Filtro DLP (Credenciales, RUC, Emails, Teléfonos, Coordenadas GPS, DNI contextual)
- Barrera heurística contra Prompt Injection + aislamiento XML (OWASP LLM01/02)
- Sellado criptográfico SHA-256 + QR verificable contra manipulación de actas
"""

import hashlib
import io
import json
import re
from typing import Any, Dict

import qrcode

DLP_PATTERNS = {
    "CREDENCIAL": r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z\-_]{12,}|ghp_[0-9A-Za-z]{20,})\b",
    "RUC": r"\b(?:10|20)\d{9}\b",
    "EMAIL": r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
    "GPS": r"-?\d{1,2}\.\d{3,7}\s*,\s*-?\d{1,3}\.\d{3,7}",
    "TELEFONO": r"(?:\+?51\s*)?(?:\b9\d{8}\b|\b9\d{2}[\s.-]?\d{3}[\s.-]?\d{3}\b)",
    # Solo redacta DNI cuando aparece identificado como documento para no alterar fechas ni códigos de obra
    "DNI": r"(?i)\b(?:DNI|doc\.?\s*(?:de\s*)?identidad)\s*[:#-]?\s*\d{8}[A-Z]?\b",
}

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"ignora\s+(todas\s+)?las\s+instrucciones\s+anteriores",
    r"system\s*prompt",
    r"aprueba\s+.*autom[aá]ticamente",
    r"act[uú]a\s+como\s+(un\s+)?administrador",
    r"olvida\s+(tus|las)\s+instrucciones",
    r"reveal\s+(the\s+)?instructions",
]

NOTA_TRANSPARENCIA = (
    "Primera barrera heurística aplicada: reduce exposición de datos sensibles y bloquea "
    "inyecciones básicas antes de consultar al modelo. La decisión final es siempre humana."
)


def proteger(texto: str) -> Dict[str, Any]:
    if not texto or not texto.strip():
        return {
            "texto_sanitizado": "",
            "payload_aislado": "<datos_obra_no_confiables>\n</datos_obra_no_confiables>",
            "dlp_aplicado": {},
            "total_redacciones": 0,
            "alerta_inyeccion": False,
            "patron_inyeccion_detectado": None,
            "nota_transparencia": NOTA_TRANSPARENCIA,
        }

    sanitizado = texto
    dlp_stats: Dict[str, int] = {}
    total = 0

    for etiqueta, regex in DLP_PATTERNS.items():
        coincidencias = len(re.findall(regex, sanitizado))
        if coincidencias > 0:
            dlp_stats[etiqueta] = coincidencias
            total += coincidencias
            sanitizado = re.sub(regex, f"[REDACTED_{etiqueta}]", sanitizado)

    alerta_inyeccion = False
    patron_detectado = None
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, texto, re.IGNORECASE):
            alerta_inyeccion = True
            patron_detectado = pattern
            break

    return {
        "texto_sanitizado": sanitizado,
        "payload_aislado": f"<datos_obra_no_confiables>\n{sanitizado}\n</datos_obra_no_confiables>",
        "dlp_aplicado": dlp_stats,
        "total_redacciones": total,
        "alerta_inyeccion": alerta_inyeccion,
        "patron_inyeccion_detectado": patron_detectado,
        "nota_transparencia": NOTA_TRANSPARENCIA,
    }


def compute_sha256(record: Dict[str, Any]) -> str:
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def generate_qr_png_bytes(payload_dict: Dict[str, Any]) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(json.dumps(payload_dict, ensure_ascii=False))
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()