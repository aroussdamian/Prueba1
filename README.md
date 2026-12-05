# ObraLab Guard — Versión Python / Streamlit Cloud (ConstruThon 2026)

Copiloto de decisiones de campo para construcción que transforma reportes desordenados de obra (mensajes, correos, actas, fotos y PDFs) en restricciones Lookahead priorizadas, impacto económico en Soles (S/), borradores de RFI con respaldo normativo RAG, despacho automatizado de alertas y actas selladas con SHA-256 + QR.

## Despliegue en Streamlit Cloud
1. Sube el contenido de esta carpeta a tu repositorio de GitHub (`app.py`, `ai_auditor.py`, `ice_engine.py`, `cyber_shield.py`, `rag_engine.py`, `base_normativa.json`, `requirements.txt`, `README.md`, `.gitignore`).
2. En **Streamlit Community Cloud** crea una nueva app apuntando al repositorio, rama `main` y archivo principal **`app.py`**.
3. En **Advanced settings -> Secrets** agrega:
```toml
GEMINI_API_KEY = "tu-clave-de-gemini"
# Opcional para envío automático por bot:
TELEGRAM_BOT_TOKEN = "tu-token-de-botfather"
```

### Cumplimiento Normativo, Privacidad y Fuentes de Datos — ConstruThon 2026

Este proyecto ha sido desarrollado bajo un esquema riguroso de cumplimiento ético, técnico y legal según las bases de ConstruThon 2026 (AECODE):

1. **Datos 100 % Sintéticos:** Todas las entradas de prueba, nombres de proyectos, contratistas, valores de probetas y reportes técnicos utilizados en este repositorio son ficticios y fueron generados exclusivamente para validación algorítmica. No se emplean datos confidenciales, expedientes técnicos reales ni información propietaria de empresas.
2. **Fuentes Oficiales y Licenciamiento Abierto:** La base de conocimiento del motor RAG opera en modo solo lectura y se nutre exclusivamente de fragmentos de normativas públicas peruanas y estándares abiertos internacionales:
   - **RNE Norma GE.030, E.060 y G.050:** Ministerio de Vivienda, Construcción y Saneamiento ([Compendio RNE](https://www.gob.pe/institucion/vivienda/informes-publicaciones/2309793-reglamento-nacional-de-edificaciones-rne) | [PDF E.060](https://ww3.vivienda.gob.pe/DGPRVU/docs/RNE/T%C3%ADtulo%20III%20Edificaciones/54%20E.060%20CONCRETO%20ARMADO%20DS%20N%C2%B0%20010-2009%20(1).pdf)).
   - **Manual de Ensayo de Materiales:** Ministerio de Transportes y Comunicaciones ([MTC](https://www.gob.pe/institucion/mtc/normas-legales/4442276-18-2016-mtc-14)).
   - **Guía Nacional BIM:** Dirección General de Programación Multianual de Inversiones - MEF ([Plan BIM Perú](https://www.mef.gob.pe/contenidos/inv_publica/anexos/anexo_RD003_2023EF6301.pdf)).
   - **Estrategia Nacional de IA (ENIA 2026–2030):** Presidencia del Consejo de Ministros ([PCM](https://www.gob.pe/institucion/pcm/informes-publicaciones/8408055-estrategia-nacional-de-inteligencia-artificial-2026-2030)).
   - **Protección de Datos Personales:** Ley N.° 29733 y D.S. N.° 016-2024-JUS ([MINJUSDH / ANPD](https://www.gob.pe/institucion/anpd/informes-publicaciones/8055470-ij-n-052-2025-jus-dgtaipd-sobre-la-inclusion-de-los-articulos-22-al-25-del-reglamento-de-la-ley-n-29733-ley-de-proteccion-de-datos-personales-aprobado-por-el-decreto-supremo-n-016-2024-jus)).
   - **Seguridad en LLMs:** [OWASP Top 10 for LLM and Generative AI](https://genai.owasp.org/initiative/owasp-top-10-for-llm-and-genai/).
   No se incluyen normas comerciales de pago sin licencia ni estándares cerrados.
3. **Capa Preventiva de Seguridad y Supervisión Humana:** La arquitectura integra sanitización heurística de identificadores (DNI, RUC, emails) y credenciales antes de consultar al modelo, aislamiento estricto de prompts para evitar inyecciones indirectas, y opera bajo el principio de "Human-in-the-Loop", donde la IA actúa como soporte técnico sin sustituir la toma de decisiones del ingeniero responsable.
