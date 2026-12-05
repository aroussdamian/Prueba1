"""Bot bidireccional de Telegram para ObraLab Guard (Eje Gobernanza en Obra Pública)."""

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional, Tuple

from ai_auditor import auditar_gobernanza_ia, construir_acta

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()

if not TELEGRAM_TOKEN:
    print("ERROR: Define TELEGRAM_BOT_TOKEN antes de iniciar el bot.")
    sys.exit(1)

BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
FILE_BASE_URL = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}"
MAX_FILE_BYTES = 10 * 1024 * 1024
PENDIENTE_TTL = 600  # segundos que el bot espera el avance reportado

# Estado por chat: evidencia recibida a la espera del % de avance reportado
pendientes: Dict[int, Dict[str, Any]] = {}

AYUDA = (
    "ObraLab Guard — Gobernanza en obra pública\n\n"
    "1) Envía una foto de la obra (o un texto) con el avance oficial en el pie de foto. "
    "Ejemplo: \"Colegio El Progreso, avance reportado 75%\".\n"
    "2) Si no indicas el porcentaje, te lo pregunto.\n"
    "3) Recibes semáforo, hallazgo, requerimientos de control y el hash SHA-256 de tu evidencia.\n\n"
    "Tus datos personales se anonimizan con DLP y los metadatos GPS/EXIF de la foto se eliminan "
    "antes del análisis. La IA sugiere; la decisión final es siempre de la autoridad."
)


def telegram_api(metodo: str, params: Dict[str, Any]) -> Dict[str, Any]:
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(f"{BASE_URL}/{metodo}", data=data)
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.loads(resp.read().decode("utf-8"))


def descargar_adjunto(msg: Dict[str, Any]) -> Tuple[Optional[bytes], Optional[str], str]:
    file_id = None
    mime_type = None
    file_name = ""
    if msg.get("photo"):
        file_id = msg["photo"][-1]["file_id"]
        mime_type = "image/jpeg"
        file_name = "foto_obra.jpg"
    elif msg.get("document"):
        doc = msg["document"]
        mime = doc.get("mime_type", "")
        size = doc.get("file_size", 0)
        if mime in ("image/jpeg", "image/png", "image/webp") and size <= MAX_FILE_BYTES:
            file_id = doc["file_id"]
            mime_type = mime
            file_name = doc.get("file_name", "adjunto_obra")
    if not file_id:
        return None, None, ""
    info = telegram_api("getFile", {"file_id": file_id})
    file_path = info.get("result", {}).get("file_path")
    if not file_path:
        return None, None, ""
    with urllib.request.urlopen(f"{FILE_BASE_URL}/{file_path}", timeout=25) as resp:
        return resp.read(), mime_type, file_name


def enviar_seguro(chat_id: int, texto: str) -> None:
    telegram_api("sendMessage", {"chat_id": chat_id, "text": texto[:3900]})


def extraer_avance(texto: str) -> Optional[int]:
    """Busca un porcentaje explícito en el texto (ej. 'avance reportado 75%')."""
    for m in re.finditer(r"(\d{1,3})\s*%", texto):
        valor = int(m.group(1))
        if 0 <= valor <= 100:
            return valor
    return None


def respuesta_numerica(texto: str) -> Optional[int]:
    """Interpreta respuestas cortas como '60', '60%' o 'avance 60'."""
    m = re.fullmatch(r"\s*(?:avance\s*)?(\d{1,3})\s*%?\s*", texto, re.IGNORECASE)
    if m and 0 <= int(m.group(1)) <= 100:
        return int(m.group(1))
    return None


def detectar_tipo_obra(texto: str) -> str:
    t = texto.lower()
    if any(k in t for k in ("pista", "vereda", "pavimento", "asfalto", "zanja", "sardinel")):
        return "Pistas y Veredas"
    if any(k in t for k in ("agua", "desague", "desagüe", "alcantarillado", "riego", "canal", "saneamiento", "reservorio")):
        return "Saneamiento / Riego"
    return "Colegio / Posta"


def ejecutar_auditoria(
    chat_id: int,
    texto: str,
    avance: int,
    file_bytes: Optional[bytes],
    file_mime: Optional[str],
) -> None:
    tipo_obra = detectar_tipo_obra(texto)
    enviar_seguro(chat_id, f"Auditando evidencia ({tipo_obra}, avance reportado {avance}%) con escudo DLP y marco legal...")
    res, err = auditar_gobernanza_ia(
        texto_crudo=texto,
        api_key=GEMINI_KEY,
        tipo_obra=tipo_obra,
        avance_reportado_pct=avance,
        uploaded_bytes=file_bytes,
        uploaded_mime=file_mime,
    )
    if err:
        enviar_seguro(chat_id, f"Aviso: {err}")
        return
    imp = res["impacto"]
    _, acta_hash = construir_acta(res)
    pasos = "\n".join(f"{i}. {a}" for i, a in enumerate(res["acciones_control"], 1))
    ref = " (referencial)" if imp["monto_es_referencial"] else ""
    lineas = [
        f"ObraLab Guard (Gobernanza) — {res['semaforo']}",
        res["titulo_corto"],
        "",
        f"Reportado vs. Visual: {imp['avance_reportado_pct']}% vs. {imp['avance_visual_pct']}%",
        f"Hallazgo: {res['hallazgo_visual']}",
        "",
        f"Requerimientos de control:\n{pasos}",
        "",
        f"Presupuesto observado{ref}: S/ {imp['monto_observado']:,}",
        f"Norma: {res['norma_id']}",
        f"Escalamiento: {res['ruta_escalamiento']}",
        "",
        f"Sello SHA-256 del acta: {acta_hash[:32]}…",
    ]
    if res.get("imagen_sha256"):
        lineas.append(f"SHA-256 de tu foto: {res['imagen_sha256'][:32]}…")
        if res["exif_info"].get("tenia_gps"):
            lineas.append("Privacidad: tu foto traía coordenadas GPS; se eliminaron antes del análisis.")
    lineas.append("La IA sugiere; la decisión final es de la autoridad competente.")
    enviar_seguro(chat_id, "\n".join(lineas))


def procesar_mensaje(msg: Dict[str, Any]) -> None:
    chat_id = msg["chat"]["id"]
    texto = (msg.get("text") or msg.get("caption") or "").strip()
    has_media = bool(msg.get("photo") or msg.get("document"))
    if not texto and not has_media:
        return

    if texto.startswith("/start") or texto.startswith("/ayuda"):
        pendientes.pop(chat_id, None)
        enviar_seguro(chat_id, AYUDA)
        return

    # ¿Es la respuesta al "¿cuál es el avance reportado?"
    pend = pendientes.get(chat_id)
    if pend and time.time() - pend["ts"] > PENDIENTE_TTL:
        pendientes.pop(chat_id, None)
        pend = None
    if pend and not has_media:
        valor = respuesta_numerica(texto)
        if valor is not None:
            pendientes.pop(chat_id, None)
            ejecutar_auditoria(chat_id, pend["texto"], valor, pend["bytes"], pend["mime"])
            return
        pendientes.pop(chat_id, None)  # otro texto: se trata como un caso nuevo

    file_bytes, file_mime, _ = descargar_adjunto(msg) if has_media else (None, None, "")
    if has_media and not file_bytes:
        enviar_seguro(chat_id, "No pude leer el adjunto. Envía una foto JPG/PNG/WEBP de hasta 10 MB.")
        return
    if not texto:
        texto = "Evalúa el avance físico y calidad visible en esta obra pública."

    avance = extraer_avance(texto)
    if avance is None:
        pendientes[chat_id] = {"texto": texto, "bytes": file_bytes, "mime": file_mime, "ts": time.time()}
        enviar_seguro(
            chat_id,
            "¿Cuál es el avance físico reportado oficialmente (portal, valorización)? "
            "Responde solo con el número, por ejemplo: 60",
        )
        return

    ejecutar_auditoria(chat_id, texto, avance, file_bytes, file_mime)


def iniciar_bot() -> None:
    print("ObraLab Guard Bot (Gobernanza) iniciado...")
    offset = 0
    while True:
        try:
            updates = telegram_api("getUpdates", {"offset": offset, "timeout": 25})
            for upd in updates.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                if not msg:
                    continue
                try:
                    procesar_mensaje(msg)
                except Exception as exc:
                    print("Error procesando mensaje:", exc)
                    try:
                        enviar_seguro(msg["chat"]["id"], "Ocurrió un error temporal. Intenta de nuevo en unos segundos.")
                    except Exception:
                        pass
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print("Error temporal:", exc)
            time.sleep(3)


if __name__ == "__main__":
    iniciar_bot()
