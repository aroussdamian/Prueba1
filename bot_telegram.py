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
from datetime import date
from typing import Any, Dict, Optional, Tuple

from ai_auditor import dispatch_telegram_alert, extraer_restricciones_ia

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


def item_a_dict(item: Any) -> Dict[str, Any]:
    if hasattr(item, "model_dump"):
        return item.model_dump()
    if isinstance(item, dict):
        return item
    return {}


def formatear_respuesta(resultado: Dict[str, Any]) -> str:
    rep_seg = resultado.get("rep_seg", {})

    if resultado.get("bloqueado"):
        patron = rep_seg.get("patron_inyeccion_detectado", "patron sospechoso")
        return (
            "BLOQUEADO POR SEGURIDAD (OWASP LLM01)\n"
            f"Se detecto un posible intento de Prompt Injection ({patron}).\n"
            "El mensaje no fue enviado al modelo de IA. Requiere revision manual del ingeniero."
        )

    redacciones = rep_seg.get("total_redacciones", 0)
    num_rag = len(resultado.get("rag_fragments", []))
    resumen = resultado.get("resumen_operativo", "").strip()
    items = resultado.get("items", [])

    lineas = [
        "ANALISIS TECNICO DE CAMPO (DLP + RAG)",
        f"Escudo DLP: {redacciones} dato(s) sensible(s) protegidos antes de consultar la IA.",
        f"Base normativa (solo lectura): {num_rag} fragmento(s) consultados.",
    ]

    if resumen:
        lineas.append(f"\nResumen:\n{resumen}")

    if items:
        lineas.append(f"\nRestricciones / Hallazgos ({len(items)}):")
        for idx, raw_item in enumerate(items[:5], 1):
            it = item_a_dict(raw_item)
            actividad = (
                it.get("actividad")
                or it.get("restriccion")
                or it.get("descripcion")
                or "Hallazgo detectado"
            )
            categoria = it.get("categoria", "GENERAL")
            norma = it.get("norma_id") or it.get("norma_fuente") or ""
            seccion = it.get("norma_seccion") or ""
            accion = (
                it.get("borrador_accion")
                or it.get("accion_recomendada")
                or it.get("borrador_rfi")
                or ""
            )

            bloque = f"\n{idx}. {actividad} [{categoria}]"
            if norma:
                bloque += f"\n   Norma: {norma}" + (f" ({seccion})" if seccion else "")
            if accion:
                bloque += f"\n   Accion sugerida (requiere validacion): {accion}"
            lineas.append(bloque)

    detalle = resultado.get("detalle", "")
    if detalle:
        lineas.append(f"\nEstado: {detalle}")

    lineas.append("\nHuman-in-the-Loop: Este reporte es apoyo tecnico y no reemplaza la aprobacion del ingeniero.")
    return "\n".join(lineas)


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
                resultado = extraer_restricciones_ia(
                    texto_crudo=texto,
                    api_key=GEMINI_KEY,
                    fecha_hoy=date.today(),
                    uploaded_bytes=file_bytes,
                    uploaded_mime=file_mime,
                    uploaded_name=file_name,
                )
                respuesta = formatear_respuesta(resultado)
                enviar_seguro(chat_id, respuesta)

        except KeyboardInterrupt:
            print("\nBot detenido.")
            break
        except Exception as exc:
            print("Error temporal (reintentando en 3s):", exc)
            time.sleep(3)


if __name__ == "__main__":
    iniciar_bot()
