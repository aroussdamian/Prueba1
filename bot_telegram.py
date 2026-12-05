"""
Bot bidireccional de Telegram para Obra Lab Guard / ICE-Pilot.
Reutiliza cyber_shield, rag_engine y ai_auditor en memoria (sin Make ni logs de terceros).
Soporta texto, fotos de obra y PDFs enviados desde el celular sin configuración para el usuario.
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional, Tuple

from ai_auditor import dispatch_telegram_alert, inspeccionar_autoconstruccion_ia

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()

if not TELEGRAM_TOKEN:
    print("ERROR: Define TELEGRAM_BOT_TOKEN antes de iniciar el bot.")
    sys.exit(1)

BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
FILE_BASE_URL = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}"
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB


def telegram_api(metodo: str, params: Dict[str, Any]) -> Dict[str, Any]:
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(f"{BASE_URL}/{metodo}", data=data)
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.loads(resp.read().decode("utf-8"))


def descargar_adjunto(msg: Dict[str, Any]) -> Tuple[Optional[bytes], Optional[str], str]:
    """Descarga foto o PDF enviado desde Telegram para análisis multimodal."""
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
    res = dispatch_telegram_alert(str(chat_id), texto, TELEGRAM_TOKEN)
    if not res.get("delivered"):
        print(f"Aviso de envio (chat {chat_id}): {res.get('message')}")


def iniciar_bot() -> None:
    # Limpia webhooks viejos (ej. si probaste Make) para evitar error 409 Conflict
    telegram_api("deleteWebhook", {"drop_pending_updates": "true"})
    print("Bot activo con cyber_shield + RAG + soporte multimodal. (Ctrl+C para detener)")

    offset = 0
    while True:
        try:
            updates = telegram_api("getUpdates", {"offset": offset, "timeout": 25})
            for upd in updates.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message")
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
                        "Hola. Envia un reporte de obra, una foto de campo o un PDF tecnico "
                        "para analizar restricciones y normativa oficial al instante.\n"
                        "Tus datos personales y credenciales se sanitizan automaticamente antes de consultar la IA.",
                    )
                    continue

                enviar_seguro(chat_id, "Procesando con escudo DLP y base normativa oficial...")

                file_bytes, file_mime, file_name = descargar_adjunto(msg)
                if not texto and file_bytes:
                    texto = "Analiza esta evidencia tecnica de obra adjunta y reporta hallazgos o incumplimientos normativos."

                print(f"Chat {chat_id} | texto={len(texto)} chars | adjunto={file_name or 'ninguno'}")
                res, err = inspeccionar_autoconstruccion_ia(
                    texto_crudo=texto,
                    api_key=GEMINI_KEY,
                    pisos=2,
                    uploaded_bytes=file_bytes,
                    uploaded_mime=file_mime,
                )
                if err:
                    enviar_seguro(chat_id, f"Aviso: {err}")
                else:
                    pasos = "\n".join(
                        f"{i}. {accion}"
                        for i, accion in enumerate(res["acciones_inmediatas"], 1)
                    )
                    respuesta = (
                        f"ObraLab Guard — {res['semaforo']}\n"
                        f"{res['titulo_corto']}\n\n"
                        f"Qué se ve: {res['que_se_ve']}\n"
                        f"Riesgo sísmico: {res['riesgo_sismico']}\n\n"
                        f"Qué hacer antes de continuar:\n{pasos}\n\n"
                        f"Ahorro estimado hoy: S/ {res['impacto']['ahorro']:,}\n"
                        f"Norma: {res['norma_id']}\n"
                        f"Ingeniero civil: {res['cuando_llamar_ingeniero']}"
                    )
                    enviar_seguro(chat_id, respuesta)

        except KeyboardInterrupt:
            print("\nBot detenido.")
            break
        except Exception as exc:
            print("Error temporal (reintentando en 3s):", exc)
            time.sleep(3)


if __name__ == "__main__":
    iniciar_bot()
