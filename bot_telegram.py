"""Bot bidireccional de Telegram para ObraLab Guard (Eje Gobernanza en Obra Pública)."""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional, Tuple

from ai_auditor import auditar_gobernanza_ia

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()

if not TELEGRAM_TOKEN:
    print("ERROR: Define TELEGRAM_BOT_TOKEN antes de iniciar el bot.")
    sys.exit(1)

BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
FILE_BASE_URL = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}"
MAX_FILE_BYTES = 10 * 1024 * 1024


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
        if mime in ("application/pdf", "image/jpeg", "image/png", "image/webp") and size <= MAX_FILE_BYTES:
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
                chat_id = msg["chat"]["id"]
                texto = (msg.get("text") or msg.get("caption") or "").strip()
                has_media = bool(msg.get("photo") or msg.get("document"))
                if not texto and not has_media:
                    continue
                if texto.startswith("/start"):
                    enviar_seguro(
                        chat_id,
                        "Hola. Envía una foto de la obra pública y el avance reportado para contrastarlo "
                        "con normas OSCE / Contraloría / RNE. Tus datos personales se anonimizan con DLP.",
                    )
                    continue
                enviar_seguro(chat_id, "Auditando evidencia con escudo DLP y marco legal...")
                file_bytes, file_mime, _ = descargar_adjunto(msg)
                if not texto and file_bytes:
                    texto = "Evalúa el avance físico y calidad visible en esta obra pública."
                res, err = auditar_gobernanza_ia(
                    texto_crudo=texto,
                    api_key=GEMINI_KEY,
                    uploaded_bytes=file_bytes,
                    uploaded_mime=file_mime,
                )
                if err:
                    enviar_seguro(chat_id, f"Aviso: {err}")
                    continue
                imp = res["impacto"]
                pasos = "\n".join(f"{i}. {a}" for i, a in enumerate(res["acciones_control"], 1))
                respuesta = (
                    f"ObraLab Guard (Gobernanza) — {res['semaforo']}\n"
                    f"{res['titulo_corto']}\n\n"
                    f"Reportado vs. Visual: {imp['avance_reportado_pct']}% vs. {imp['avance_visual_pct']}%\n"
                    f"Hallazgo: {res['hallazgo_visual']}\n\n"
                    f"Requerimientos de control:\n{pasos}\n\n"
                    f"Presupuesto observado: S/ {imp['monto_observado']:,}\n"
                    f"Norma: {res['norma_id']}\n"
                    f"Escalamiento: {res['ruta_escalamiento']}"
                )
                enviar_seguro(chat_id, respuesta)
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print("Error temporal:", exc)
            time.sleep(3)


if __name__ == "__main__":
    iniciar_bot()
