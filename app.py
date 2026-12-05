"""ObraLab Guard — Versión Streamlit (Eje 4: Gobernanza en Obra Pública)."""

import copy
import os
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from ai_auditor import auditar_gobernanza_ia, construir_acta, dispatch_telegram_alert
from cyber_shield import compute_sha256, generate_qr_png_bytes, proteger, sha256_bytes
from rag_engine import READ_ONLY_NORMATIVE_BASE
from ui_theme import inject_theme, render_landing_hero

DEMO_DIR = Path(__file__).resolve().parent / "demo_images"


def obtener_secreto(nombre: str) -> str:
    try:
        if nombre in st.secrets:
            return str(st.secrets[nombre])
    except Exception:
        pass
    return os.getenv(nombre, "")


st.set_page_config(
    page_title="ObraLab Guard | Gobernanza y Control en Obra Pública",
    page_icon="🏛️",
    layout="wide",
)

inject_theme()

CASOS_DEMO = [
    {
        "id": "avance",
        "boton": "01. Colegio: 75% reportado vs. zapatas",
        "tipo_obra": "Colegio / Posta",
        "avance": 75,
        "imagen": DEMO_DIR / "demo_avance_fantasma.jpg",
        "texto": (
            "El portal municipal indica 75% de avance físico valorizado en la obra del colegio "
            "del sector El Progreso, pero hoy los padres de familia tomamos esta foto y solo hay "
            "zapatas y fierros saliendo del suelo."
        ),
    },
    {
        "id": "abandono",
        "boton": "02. Pista paralizada y zanja abierta",
        "tipo_obra": "Pistas y Veredas",
        "avance": 45,
        "imagen": DEMO_DIR / "demo_abandono_obra.jpg",
        "texto": (
            "Llevamos 3 semanas sin trabajadores en la obra de pistas y veredas de nuestra cuadra. "
            "Dejaron la zanja abierta con los conos caídos y nadie informa por qué se detuvo. "
            "Reporta vecino DNI 45891234 / 987654321."
        ),
    },
    {
        "id": "calidad",
        "boton": "03. Vereda nueva con cangrejeras",
        "tipo_obra": "Pistas y Veredas",
        "avance": 90,
        "imagen": DEMO_DIR / "demo_calidad_publica.jpg",
        "texto": (
            "La contratista quiere entregar mañana la obra de veredas al 90% de avance para cobrar "
            "la liquidación, pero el concreto nuevo tiene huecos y piedra expuesta en toda la esquina."
        ),
    },
]

if "gob_texto" not in st.session_state:
    st.session_state["gob_texto"] = CASOS_DEMO[0]["texto"]
if "gob_tipo" not in st.session_state:
    st.session_state["gob_tipo"] = CASOS_DEMO[0]["tipo_obra"]
if "gob_avance" not in st.session_state:
    st.session_state["gob_avance"] = CASOS_DEMO[0]["avance"]
if "gob_demo_img" not in st.session_state:
    img0 = CASOS_DEMO[0]["imagen"]
    st.session_state["gob_demo_img"] = str(img0) if img0.exists() else None
if "gob_result" not in st.session_state:
    st.session_state["gob_result"] = None
if "gob_acta" not in st.session_state:
    st.session_state["gob_acta"] = None

api_key_gemini = obtener_secreto("GEMINI_API_KEY")
modelo_gemini = obtener_secreto("GEMINI_MODEL") or None
telegram_token = obtener_secreto("TELEGRAM_BOT_TOKEN")

with st.sidebar:
    st.header("Parámetros de Control")
    st.caption(
        "Configura el tipo de proyecto y el avance oficial reportado para contrastarlo con la foto."
    )
    st.caption(
        "Estado del servidor: "
        + ("Gemini activo" if api_key_gemini else "Falta GEMINI_API_KEY")
        + " · "
        + ("Telegram listo" if telegram_token else "Telegram en vista previa")
    )

    if not any(c["imagen"].exists() for c in CASOS_DEMO):
        st.caption("Sin carpeta demo_images/: los casos demo cargan solo el texto. Sube tu propia foto.")

render_landing_hero()

tab1, tab2, tab3 = st.tabs([
    "1. Fiscalización Visual",
    "2. Acta QR y SHA-256",
    "3. Marco Legal (RAG)",
])

with tab1:
    st.markdown('<div class="scenario-marker"></div>', unsafe_allow_html=True)
    cols_demo = st.columns(3)
    for col, caso in zip(cols_demo, CASOS_DEMO):
        if col.button(caso["boton"], use_container_width=True):
            st.session_state["gob_texto"] = caso["texto"]
            st.session_state["gob_tipo"] = caso["tipo_obra"]
            st.session_state["gob_avance"] = caso["avance"]
            st.session_state["gob_demo_img"] = str(caso["imagen"]) if caso["imagen"].exists() else None
            st.session_state["gob_result"] = None
            st.session_state["gob_acta"] = None
            st.rerun()

    col_izq, col_der = st.columns([5, 7], gap="large")

    with col_izq:
        archivo = st.file_uploader(
            "Subir fotografía de campo de la obra pública:",
            type=["jpg", "jpeg", "png", "webp"],
        )
        img_bytes = None
        img_mime = "image/jpeg"
        if archivo is not None:
            img_bytes = archivo.getvalue()
            img_mime = archivo.type or "image/jpeg"
            st.image(img_bytes, caption="Evidencia cargada", use_container_width=True)
        elif st.session_state.get("gob_demo_img"):
            demo_path = Path(st.session_state["gob_demo_img"])
            if demo_path.exists():
                img_bytes = demo_path.read_bytes()
                st.image(img_bytes, caption="Caso de prueba seleccionado", use_container_width=True)

        tipo_obra = st.selectbox(
            "Tipo de proyecto público:",
            options=["Colegio / Posta", "Pistas y Veredas", "Saneamiento / Riego"],
            index=["Colegio / Posta", "Pistas y Veredas", "Saneamiento / Riego"].index(
                st.session_state["gob_tipo"]
            ),
        )
        avance_rep = st.slider(
            "Avance físico reportado en portal o valorización (%):",
            min_value=0,
            max_value=100,
            value=int(st.session_state["gob_avance"]),
            step=5,
        )
        presupuesto = st.number_input(
            "Presupuesto contractual de la obra (S/) — opcional:",
            min_value=0,
            value=0,
            step=10000,
            help="Si lo dejas en 0 se usa una estimación referencial por tipo de obra. "
            "Para un caso real, toma el monto de INFOBRAS o del contrato.",
        )
        texto = st.text_area(
            "Reporte ciudadano / acta / observación de campo:",
            key="gob_texto",
            height=130,
        )
        dlp = proteger(texto)
        st.caption(
            f"Escudo DLP: {dlp['total_redacciones']} datos del veedor redactados · "
            + ("Alerta de inyección" if dlp["alerta_inyeccion"] else "Sin inyección detectada")
        )

        if st.button("Verificar avance y control", type="primary", use_container_width=True):
            with st.spinner("Contrastando evidencia visual contra marco legal OSCE / Contraloría..."):
                res, err = auditar_gobernanza_ia(
                    texto_crudo=texto,
                    api_key=api_key_gemini,
                    tipo_obra=tipo_obra,
                    avance_reportado_pct=avance_rep,
                    uploaded_bytes=img_bytes,
                    uploaded_mime=img_mime,
                    presupuesto_total=int(presupuesto) or None,
                    modelo=modelo_gemini,
                )
            if err:
                st.error(err)
            else:
                st.session_state["gob_result"] = res
                dossier, sha_hash = construir_acta(res)
                qr_bytes = generate_qr_png_bytes(
                    {
                        "sistema": "ObraLab-Gobernanza",
                        "sha256": sha_hash,
                        "foto_sha256": (res.get("imagen_sha256") or "")[:16],
                    }
                )
                st.session_state["gob_acta"] = {
                    "dossier": dossier,
                    "hash": sha_hash,
                    "qr": qr_bytes,
                }

    with col_der:
        res = st.session_state.get("gob_result")
        if not res:
            st.info(
                "Elige uno de los 3 casos públicos arriba o sube una foto de campo y presiona "
                "'Verificar avance y control'."
            )
        else:
            sem = res["semaforo"]
            if sem == "DETENER":
                st.error(f"ALERTA ROJA — {res['titulo_corto']}")
            elif sem == "CORREGIR":
                st.warning(f"OBSERVADO — {res['titulo_corto']}")
            else:
                st.success(f"COHERENTE — {res['titulo_corto']}")

            st.caption(
                f"Partida: {res['partida_observada']} · Modelo: {res['model_used']}"
            )

            exif = res.get("exif_info", {})
            if exif.get("hubo_imagen"):
                st.caption(
                    "Privacidad de la foto: metadatos EXIF/GPS eliminados antes del análisis"
                    + (" (la foto contenía coordenadas GPS)." if exif.get("tenia_gps") else ".")
                )

            c1, c2 = st.columns(2)
            c1.markdown(f"**Contraste visual en campo:**\n\n{res['hallazgo_visual']}")
            c2.markdown(f"**Impacto en recursos públicos:**\n\n{res['riesgo_gobernanza']}")

            st.markdown("**3 requerimientos formales de control:**")
            for idx, req in enumerate(res["acciones_control"], 1):
                st.checkbox(f"{idx}. {req}", key=f"req_{idx}_{res['titulo_corto'][:10]}")

            imp = res["impacto"]
            m1, m2, m3 = st.columns(3)
            m1.metric(
                "Reportado vs. Visual",
                f"{imp['avance_reportado_pct']}% vs. {imp['avance_visual_pct']}%",
                f"Brecha {imp['brecha_pct']}%",
            )
            m2.metric(
                "Presupuesto en riesgo" + (" (ref.)" if imp["monto_es_referencial"] else ""),
                f"S/ {imp['monto_observado']:,}",
            )
            m3.metric("Recursos protegidos", f"S/ {imp['recursos_protegidos']:,}")

            if imp["monto_es_referencial"]:
                st.caption(
                    "Montos referenciales por tipo de obra. Ingresa el presupuesto contractual "
                    "(INFOBRAS) para un cálculo sobre el monto real."
                )

            norma = res["norma_obj"]
            st.markdown(
                f"**Sustento normativo (resumen referencial):** {norma['fuente']} — {norma['seccion']} "
                f"([fuente]({norma['url_oficial']}))"
            )
            st.info(f"**Escalamiento institucional:** {res['ruta_escalamiento']}")

            resumen_msg = (
                f"ObraLab Guard (Gobernanza) — {sem}\n"
                f"{res['titulo_corto']}\n"
                f"Reportado: {imp['avance_reportado_pct']}% vs Visual: {imp['avance_visual_pct']}%\n"
                f"Presupuesto observado{' (ref.)' if imp['monto_es_referencial'] else ''}: S/ {imp['monto_observado']:,}\n"
                f"Norma: {res['norma_id']}"
            )
            b1, b2 = st.columns(2)
            b1.link_button(
                "Compartir por WhatsApp",
                f"https://wa.me/?text={urllib.parse.quote(resumen_msg)}",
                use_container_width=True,
            )
            tg_target = b2.text_input("Chat ID Telegram (opcional):", key="tg_target")
            if b2.button("Enviar alerta Telegram", use_container_width=True):
                desp = dispatch_telegram_alert(tg_target, resumen_msg, telegram_token)
                if desp["delivered"]:
                    st.success(desp["message"])
                else:
                    st.info(desp["message"])

with tab2:
    acta = st.session_state.get("gob_acta")
    if not acta:
        st.info("Ejecuta primero una verificación en la pestaña 1 para sellar el Acta QR.")
    else:
        vc1, vc2 = st.columns([3, 7])
        vc1.image(acta["qr"], caption="QR de verificación SHA-256", width=220)
        vc2.markdown("**Hash SHA-256 oficial emitido:**")
        vc2.code(acta["hash"], language="text")

        foto_hash = acta["dossier"].get("imagen_sha256")
        if foto_hash:
            vc2.markdown("**Hash SHA-256 de la fotografía original (evidencia):**")
            vc2.code(foto_hash, language="text")
            foto_chk = vc2.file_uploader(
                "Verificar una foto contra el acta:", type=["jpg", "jpeg", "png", "webp"], key="chk_foto"
            )
            if foto_chk is not None:
                if sha256_bytes(foto_chk.getvalue()) == foto_hash:
                    vc2.success("FOTO ÍNTEGRA — coincide con la evidencia sellada en el acta.")
                else:
                    vc2.error("FOTO DISTINTA — no coincide con la evidencia sellada en el acta.")
        else:
            vc2.caption("Esta acta se emitió sin fotografía; solo el texto está sellado.")

        monto_orig = int(acta["dossier"]["monto_observado"])
        monto_prueba = vc2.number_input(
            "Simular alteración en el monto observado (S/):",
            min_value=0,
            value=monto_orig,
            step=1000,
        )
        test_doc = copy.deepcopy(acta["dossier"])
        test_doc["monto_observado"] = int(monto_prueba)
        recalc = compute_sha256(test_doc)
        if recalc == acta["hash"]:
            vc2.success("ACTA ÍNTEGRA — El sello SHA-256 coincide exactamente con el original.")
        else:
            vc2.error(f"ALERTA DE MANIPULACIÓN — Hash recalculado: {recalc}")

with tab3:
    q = st.text_input("Buscar norma (ej. valorización, INFOBRAS, adicional, GE.030):", "")
    for frag in READ_ONLY_NORMATIVE_BASE:
        if q.strip().lower() and q.strip().lower() not in str(frag).lower():
            continue
        with st.expander(f"{frag['id']} · {frag['fuente']} — {frag['tema']}"):
            st.caption(frag["seccion"])
            st.write(frag["contenido"])
            st.caption(f"Estado: {frag.get('estado_verificacion', 'sin verificar')} · Verificado el {frag.get('verificado_el', '—')}")
            st.markdown(f"[Ver fuente]({frag['url_oficial']})")
