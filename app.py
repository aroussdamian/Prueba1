import os
import urllib.parse
from datetime import datetime, timezone
import streamlit as st

from ai_auditor import inspeccionar_autoconstruccion_ia
from cyber_shield import compute_sha256, generate_qr_png_bytes, proteger
from rag_engine import find_fragment_by_id, READ_ONLY_NORMATIVE_BASE

st.set_page_config(
    page_title="ObraLab Guard | Autoconstrucción Segura",
    page_icon="🏗️",
    layout="wide",
)

def obtener_secreto(nombre: str) -> str:
    try:
        if nombre in st.secrets:
            return str(st.secrets[nombre])
    except Exception:
        pass
    return os.getenv(nombre, "")

api_key = obtener_secreto("GEMINI_API_KEY")

CASOS_DEMO = {
    "01. Columna antes de vaciar": (
        "Maestro, ya armamos la columna de la esquina para vaciar el 2do piso mañana. "
        "El fierro quedó pegado a la madera y los estribos están cada 25 cm porque faltó alambre.",
        2,
    ),
    "02. Muro con ladrillo pandereta": (
        "Estamos levantando el muro exterior donde apoyará el techo del 2do piso usando ladrillo pandereta "
        "porque es más liviano, y la columna ya fue vaciada antes sin dejar dientes.",
        2,
    ),
    "03. Grieta diagonal post-sismo": (
        "Después del temblor apareció una rajadura diagonal a 45 grados desde la esquina de la ventana "
        "hasta el zócalo en la sala del primer piso. ¿La resanamos con cemento?",
        2,
    ),
}

if "ctx_obra" not in st.session_state:
    st.session_state["ctx_obra"] = ""
if "pisos_obra" not in st.session_state:
    st.session_state["pisos_obra"] = 2
if "res_auto" not in st.session_state:
    st.session_state["res_auto"] = None

st.title("ObraLab Guard — Inspección de Autoconstrucción")
st.caption("Eje Autoconstrucción y Prevención Sísmica · Norma Técnica Peruana RNE E.060 / E.070")

tab_inspeccion, tab_qr, tab_normas = st.tabs([
    "1. Revisar Obra por Foto",
    "2. Ficha QR Verificable",
    "3. Normativa RNE",
])

with tab_inspeccion:
    c1, c2, c3 = st.columns(3)
    for col, (label, (texto_demo, pisos_demo)) in zip([c1, c2, c3], CASOS_DEMO.items()):
        if col.button(label, use_container_width=True):
            st.session_state["ctx_obra"] = texto_demo
            st.session_state["pisos_obra"] = pisos_demo
            st.session_state["res_auto"] = None
            st.rerun()

    col_izq, col_der = st.columns([5, 7], gap="large")

    with col_izq:
        foto = st.file_uploader(
            "Sube una foto de tu columna, muro o grieta:",
            type=["jpg", "jpeg", "png", "webp"],
        )
        if foto:
            st.image(foto, caption="Evidencia de obra", use_container_width=True)

        pisos = st.radio(
            "Altura de la vivienda:",
            options=[1, 2, 3],
            format_func=lambda x: "3+ pisos" if x == 3 else f"{x} piso(s)",
            horizontal=True,
            index=max(0, min(2, st.session_state["pisos_obra"] - 1)),
        )
        contexto = st.text_area(
            "¿Qué estás construyendo o qué te preocupa?",
            key="ctx_obra",
            height=130,
            placeholder="Ej. Vamos a vaciar esta columna mañana o apareció esta grieta tras el sismo...",
        )
        dlp = proteger(contexto)
        st.caption(f"Privacidad DLP activa: {dlp['total_redacciones']} datos personales redactados.")

        if st.button("Analizar con Norma RNE", type="primary", use_container_width=True):
            if not foto and not contexto.strip():
                st.warning("Sube una foto o describe el problema de la obra.")
            else:
                with st.spinner("Inspeccionando con Gemini Vision y base RNE..."):
                    res, err = inspeccionar_autoconstruccion_ia(
                        texto_crudo=contexto,
                        api_key=api_key,
                        pisos=pisos,
                        uploaded_bytes=foto.getvalue() if foto else None,
                        uploaded_mime=foto.type if foto else None,
                    )
                if err:
                    st.error(err)
                else:
                    st.session_state["res_auto"] = res

    with col_der:
        res = st.session_state.get("res_auto")
        if not res:
            st.info(
                "Sube una fotografía de la obra o elige uno de los 3 casos de prueba arriba para recibir "
                "el semáforo de riesgo, 3 acciones antes de vaciar y el ahorro estimado."
            )
        else:
            sem = res["semaforo"]
            if sem == "DETENER":
                st.error(f"🔴 DETENER VACIADO / REVISAR URGENTE — {res['titulo_corto']}")
            elif sem == "CORREGIR":
                st.warning(f"🟡 CORREGIR ANTES DE CONTINUAR — {res['titulo_corto']}")
            else:
                st.success(f"🟢 CONFORME — {res['titulo_corto']}")

            st.caption(f"Elemento detectado: {res['elemento_detectado']} · Modelo: {res['model_used']}")

            d1, d2 = st.columns(2)
            d1.markdown(f"**Qué se observa:**\n\n{res['que_se_ve']}")
            d2.markdown(f"**Riesgo ante un sismo:**\n\n{res['riesgo_sismico']}")

            st.markdown("**3 acciones inmediatas antes de continuar:**")
            for idx, paso in enumerate(res["acciones_inmediatas"], 1):
                st.checkbox(f"{idx}. {paso}", key=f"chk_{idx}_{res['titulo_corto'][:10]}")

            imp = res["impacto"]
            m1, m2, m3 = st.columns(3)
            m1.metric("Corregir hoy", f"S/ {imp['costo_hoy']:,}")
            m2.metric("Demoler después", f"S/ {imp['costo_despues']:,}")
            m3.metric("Ahorro estimado", f"S/ {imp['ahorro']:,}")

            norma = find_fragment_by_id(res["norma_id"])
            if norma:
                st.markdown(f"**Norma:** {norma['fuente']} — {norma['seccion']} ([fuente]({norma['url_oficial']}))")
            st.info(f"**Criterio profesional:** {res['cuando_llamar_ingeniero']}")

            msg_wa = (
                f"ObraLab Guard ({sem})\n"
                f"{res['titulo_corto']}\n"
                f"Observación: {res['que_se_ve']}\n"
                f"Acciones: " + " | ".join(res["acciones_inmediatas"])
            )
            wa_url = f"https://wa.me/?text={urllib.parse.quote(msg_wa)}"
            st.link_button("Compartir reporte por WhatsApp", wa_url)

with tab_qr:
    res = st.session_state.get("res_auto")
    if not res:
        st.info("Realiza primero una inspección en la pestaña 1 para emitir la Ficha QR.")
    else:
        dossier = {
            "semaforo": res["semaforo"],
            "elemento": res["elemento_detectado"],
            "norma": res["norma_id"],
            "acciones": res["acciones_inmediatas"],
            "ahorro_soles": res["impacto"]["ahorro"],
            "fecha": datetime.now(timezone.utc).isoformat(),
        }
        sha_hash = compute_sha256(dossier)
        qr_bytes = generate_qr_png_bytes({"sistema": "ObraLab-Guard", "sha256": sha_hash[:24]})

        qc1, qc2 = st.columns([3, 7])
        qc1.image(qr_bytes, caption="QR de pre-inspección", width=220)
        qc2.subheader(res["titulo_corto"])
        qc2.write(f"**Semáforo:** {res['semaforo']} · **Norma:** {res['norma_id']}")
        qc2.write(f"**Sello SHA-256:** `{sha_hash}`")
        qc2.write(f"**Derivación técnica:** {res['cuando_llamar_ingeniero']}")

with tab_normas:
    q = st.text_input("Buscar norma o tema (ej. E.070, pandereta, estribo, grieta):", "")
    for frag in READ_ONLY_NORMATIVE_BASE:
        if q.strip().lower() and q.strip().lower() not in str(frag).lower():
            continue
        with st.expander(f"{frag['id']} · {frag['fuente']} — {frag['tema']}"):
            st.caption(frag["seccion"])
            st.write(frag["contenido"])
            st.markdown(f"[Fuente oficial]({frag['url_oficial']})")
