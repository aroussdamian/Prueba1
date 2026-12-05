# ObraLab Guard — Versión Streamlit (Eje 4: Gobernanza en Obra Pública)

Paquete completo en Python listo para ejecutar en local o desplegar en **Streamlit Cloud**, conservando el tema arquitectónico oscuro con ciudad isométrica 3D animada (`ui_theme.py` + `assets/styles.css`), escudo DLP + SHA-256 + QR (`cyber_shield.py`), RAG en modo solo lectura (`base_normativa.json` + `rag_engine.py`) y soporte multimodal con Gemini (`ai_auditor.py`).

## Cómo ejecutarlo en tu computadora

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="TU_CLAVE_DE_GEMINI"
streamlit run app.py
```

En Windows (PowerShell):

```powershell
pip install -r requirements.txt
$env:GEMINI_API_KEY="TU_CLAVE_DE_GEMINI"
streamlit run app.py
```

Para ejecutar el bot de Telegram opcional:

```bash
export TELEGRAM_BOT_TOKEN="TU_TOKEN_BOT"
python bot_telegram.py
```
