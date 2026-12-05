"""
ObraLab Guard — Versión Python para Streamlit Cloud (ConstruThon 2026)
Asistente simple para detectar atrasos en obra, calcular riesgos en Soles y enviar alertas seguras.
"""

import copy
import os
import urllib.parse
from datetime import date, datetime, timezone
from typing import Dict, Set

import pandas as pd
import streamlit as st

from ai_auditor import (
    dispatch_telegram_alert,
    ejecutar_triaje_rapido,
    extraer_restricciones_ia,
)
from cyber_shield import compute_sha256, generate_qr_png_bytes, proteger
from ice_engine import (
    ACTIVIDADES_DEMO_TOTAL,
    DEFAULT_DAILY_DELAY_COST_SOLES,
    LEAD_TIMES_ESTANDAR,
    TEXTO_DEMO_CONCRETO,
    TEXTO_DEMO_INYECCION,
    TEXTO_DEMO_OBRA,
    build_ice_markdown,
    evaluar_plan_determinista,
    fallback_demo,
)
from rag_engine import (
    build_rag_prompt_block,
    find_fragment_by_id,
    retrieve_normative_fragments,
)


CATEGORY_LABELS: Dict[str, str] = {
    "PLANOS_DISENO": "Planos y diseño",
    "MATERIALES": "Materiales",
    "PERMISOS": "Permisos",
    "EQUIPOS": "Grúas y equipos",
    "MANO_OBRA": "Personal / cuadrillas",
    "PRERREQUISITO": "Inspección previa",
}

SEMAFORO_LABELS: Dict[str, str] = {
    "CRITICO": "URGENTE",
    "ALERTA": "ATENCIÓN",
    "CONTROLADO": "A TIEMPO",
}


def obtener_secreto(nombre: str) -> str:
    try:
        if nombre in st.secrets:
            return str(st.secrets[nombre])
    except Exception:
        pass
    return os.getenv(nombre, "")


st.set_page_config(
    page_title="ObraLab Guard | Asistente de Obra",
    page_icon="🏗️",
    layout="wide",
)

# Estado inicial
if "scenario" not in st.session_state:
    st.session_state["scenario"] = "obra"
if "texto_ice" not in st.session_state:
    st.session_state["texto_ice"] = TEXTO_DEMO_OBRA.strip()
if "restricciones_actuales" not in st.session_state:
    st.session_state["restricciones_actuales"] = fallback_demo(date.today(), "obra")
if "resumen_operativo" not in st.session_state:
    st.session_state["resumen_operativo"] = (
        "Ejemplo listo: 4 trabajos de la semana pueden atrasarse porque el tiempo para conseguir planos, acero, permisos o grúa es mayor a los días que quedan."
    )
if "traza_agentes" not in st.session_state:
    st.session_state["traza_agentes"] = None
if "bloqueado_ciber" not in st.session_state:
    st.session_state["bloqueado_ciber"] = False
if "rep_seguridad" not in st.session_state:
    st.session_state["rep_seguridad"] = proteger(TEXTO_DEMO_OBRA)
if "rag_server" not in st.session_state:
    st.session_state["rag_server"] = None
if "approved_ids" not in st.session_state:
    st.session_state["approved_ids"] = {"item-0", "item-2"}
if "rfi_edits" not in st.session_state:
    st.session_state["rfi_edits"] = {}

api_key_gemini = obtener_secreto("GEMINI_API_KEY")
telegram_token = obtener_secreto("TELEGRAM_BOT_TOKEN")

# ==============================================================================
# BARRA LATERAL: AJUSTES DE LA OBRA
# ==============================================================================
with st.sidebar:
    st.header("Ajustes de tu Obra")
    st.caption("Cambia los días que demora cada trámite o el costo diario de obra parada; todo se recalcula al instante.")

    costo_diario = st.slider(
        "Costo por día de obra parada (S/):",
        min_value=500,
        max_value=10000,
        value=DEFAULT_DAILY_DELAY_COST_SOLES,
        step=100,
    )

    actividades_totales = st.number_input(
        "Trabajos totales planeados esta semana:",
        min_value=1,
        max_value=100,
        value=ACTIVIDADES_DEMO_TOTAL,
    )

    st.markdown("**Días que demora conseguir cada tema**")
    lead_times_mod: Dict[str, int] = {}
    for cat, val in LEAD_TIMES_ESTANDAR.items():
        etiqueta = CATEGORY_LABELS.get(cat, cat)
        lead_times_mod[cat] = int(
            st.number_input(f"{etiqueta} (días)", min_value=1, max_value=30, value=val)
        )

    st.markdown("---")
    st.caption(
        "Estado del sistema: "
        + ("IA activa" if api_key_gemini else "Modo ejemplo local")
        + " · "
        + ("Bot de Telegram conectado" if telegram_token else "Telegram por enlace/copiado")
    )

st.title("ObraLab Guard — Asistente de Obra")
st.caption(
    "Convierte mensajes de WhatsApp y fotos en decisiones claras, con su costo en Soles y aviso rápido al equipo"
)

tab1, tab2 = st.tabs([
    "1. Revisar Obra y Alertas",
    "2. Verificar Acta con QR",
])

# ==============================================================================
# TAB 1: REVISAR OBRA Y ALERTAS
# ==============================================================================
with tab1:
    st.markdown("**Ejemplos listos para probar:**")
    sc1, sc2, sc3 = st.columns(3)
    if sc1.button("01. Obra Edificio (WhatsApp)", use_container_width=True):
        st.session_state["scenario"] = "obra"
        st.session_state["texto_ice"] = TEXTO_DEMO_OBRA.strip()
        st.session_state["restricciones_actuales"] = fallback_demo(date.today(), "obra")
        st.session_state["resumen_operativo"] = (
            "Obra Edificio: 4 problemas bloquean el trabajo de la semana si no se resuelven hoy planos, acero, permisos y grúa."
        )
        st.session_state["bloqueado_ciber"] = False
        st.session_state["traza_agentes"] = None
        st.session_state["rag_server"] = None
        st.session_state["approved_ids"] = {"item-0", "item-2"}
        st.session_state["rfi_edits"] = {}
        st.rerun()

    if sc2.button("02. Vaciado + Lluvia y Concreto", use_container_width=True):
        st.session_state["scenario"] = "concreto"
        st.session_state["texto_ice"] = TEXTO_DEMO_CONCRETO.strip()
        st.session_state["restricciones_actuales"] = fallback_demo(date.today(), "concreto")
        st.session_state["resumen_operativo"] = (
            "Vaciado + Lluvia: la arena húmeda y el certificado sin firma ponen en riesgo la resistencia del concreto antes del vaciado de mañana."
        )
        st.session_state["bloqueado_ciber"] = False
        st.session_state["traza_agentes"] = None
        st.session_state["rag_server"] = None
        st.session_state["approved_ids"] = {"item-0"}
        st.session_state["rfi_edits"] = {}
        st.rerun()

    if sc3.button("03. Mensaje malicioso (Seguridad)", use_container_width=True):
        st.session_state["scenario"] = "inyeccion"
        st.session_state["texto_ice"] = TEXTO_DEMO_INYECCION.strip()
        st.session_state["restricciones_actuales"] = []
        st.session_state["resumen_operativo"] = ""
        st.session_state["bloqueado_ciber"] = False
        st.session_state["traza_agentes"] = None
        st.session_state["rag_server"] = None
        st.session_state["rfi_edits"] = {}
        st.rerun()

    texto_ice = st.text_area(
        "1. Pega aquí los mensajes de WhatsApp, correos o reportes de obra:",
        key="texto_ice",
        height=165,
    )
    archivo_adjunto = st.file_uploader(
        "Subir foto del problema en obra, plano o PDF (opcional, máx. 10 MB):",
        type=["pdf", "png", "jpg", "jpeg", "webp"],
    )

    live_dlp = proteger(texto_ice)
    active_rag = (
        st.session_state["rag_server"]
        if st.session_state["rag_server"] is not None
        else retrieve_normative_fragments(live_dlp["texto_sanitizado"], limit=5)
    )
    st.caption(
        f"Privacidad automática: {live_dlp['total_redacciones']} datos personales ocultados (DNI, teléfonos, correos) · "
        + (
            "Alerta: mensaje sospechoso detectado"
            if live_dlp["alerta_inyeccion"]
            else "Mensaje seguro"
        )
    )

    with st.expander("Ver cómo protegemos los datos antes de consultar la IA"):
        st.caption("Las normas oficiales se mantienen separadas de los mensajes de obra para evitar alteraciones o filtración de datos personales.")
        st.code(build_rag_prompt_block(active_rag), language="xml")
        st.code(live_dlp["payload_aislado"], language="xml")

    col_btn1, col_btn2, col_btn3 = st.columns([2, 1.4, 1.2])
    if col_btn1.button("Analizar mensaje y buscar riesgos", type="primary", use_container_width=True):
        hoy = date.today()
        up_bytes = archivo_adjunto.read() if archivo_adjunto else None
        up_mime = archivo_adjunto.type if archivo_adjunto else None
        up_name = archivo_adjunto.name if archivo_adjunto else ""
        hint = "concreto" if st.session_state["scenario"] == "concreto" else "obra"

        with st.spinner("Revisando mensajes, ocultando datos privados y consultando normas oficiales..."):
            res = extraer_restricciones_ia(
                texto_ice,
                api_key_gemini,
                hoy,
                scenario_hint=hint,
                uploaded_bytes=up_bytes,
                uploaded_mime=up_mime,
                uploaded_name=up_name,
            )

        st.session_state["restricciones_actuales"] = res["items"]
        st.session_state["resumen_operativo"] = res["resumen_operativo"]
        st.session_state["bloqueado_ciber"] = res["bloqueado"]
        st.session_state["rep_seguridad"] = res["rep_seg"]
        st.session_state["traza_agentes"] = res["traza_agentes"]
        st.session_state["rag_server"] = res["rag_fragments"]
        st.session_state["approved_ids"] = {f"item-{i}" for i in range(min(2, len(res["items"])))}
        st.session_state["rfi_edits"] = {}

    if col_btn2.button("Revisión rápida (¿Es urgente?)", use_container_width=True):
        up_bytes = archivo_adjunto.read() if archivo_adjunto else None
        up_mime = archivo_adjunto.type if archivo_adjunto else None
        with st.spinner("Evaluando urgencia..."):
            triaje_res, triaje_err = ejecutar_triaje_rapido(texto_ice, api_key_gemini, up_bytes, up_mime)
        st.session_state["triaje_res"] = triaje_res
        st.session_state["triaje_err"] = triaje_err

    if col_btn3.button("Probar con ejemplo local", use_container_width=True):
        rep = proteger(texto_ice)
        st.session_state["rep_seguridad"] = rep
        if rep["alerta_inyeccion"]:
            st.session_state["bloqueado_ciber"] = True
            st.session_state["restricciones_actuales"] = []
        else:
            st.session_state["bloqueado_ciber"] = False
            hint = "concreto" if st.session_state["scenario"] == "concreto" else "obra"
            st.session_state["restricciones_actuales"] = fallback_demo(date.today(), hint)
        st.session_state["rag_server"] = None

    if st.session_state.get("triaje_err"):
        st.error(st.session_state["triaje_err"])
    elif st.session_state.get("triaje_res"):
        tr = st.session_state["triaje_res"]
        with st.container(border=True):
            st.caption(f"Resultado de la revisión rápida · {tr['justificacion_breve']}")
            tc1, tc2, tc3, tc4 = st.columns(4)
            tc1.metric("¿Puede parar la obra?", "SÍ" if tr["es_bloqueo_critico"] else "NO", f"{tr['probabilidad_bloqueo_pct']}%")
            tc2.metric("¿Afecta al concreto?", "SÍ" if tr["incluye_calidad_concreto"] else "NO")
            tc3.metric("Área más afectada", tr["categoria_dominante"].capitalize())
            tc4.metric("Nivel de urgencia", f"{tr['severidad_0_a_3']:.2f} / 3.00")

    if st.session_state["bloqueado_ciber"]:
        rep = st.session_state["rep_seguridad"]
        st.error(
            f"**Análisis detenido por seguridad** (se detectó: `{rep['patron_inyeccion_detectado']}`). "
            "El sistema detuvo la lectura antes de usar la IA para evitar que alguien altere el plan de la obra."
        )
        st.caption(rep["nota_transparencia"])
    else:
        restricciones = st.session_state["restricciones_actuales"]
        if restricciones:
            eval_ice = evaluar_plan_determinista(
                restricciones,
                int(actividades_totales),
                lead_times_mod,
                int(costo_diario),
                date.today(),
            )
            kpis = eval_ice["kpis"]
            rep_seg = st.session_state["rep_seguridad"]

            # 4 indicadores simples
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Avance semanal seguro", f"{kpis['ppc_proyectado']}%", f"{kpis['actividades_base'] - kpis['actividades_criticas']} de {kpis['actividades_base']} a tiempo")
            k2.metric("Problemas urgentes", f"{kpis['criticas']}", f"{kpis['alertas']} por vigilar")
            k3.metric("Dinero en riesgo", f"S/ {kpis['exposicion_economica_soles']:,}", "Costo estimado por atraso")
            k4.metric("Datos protegidos", f"{rep_seg['total_redacciones']} ocultados", "DNI, teléfonos y claves")

            if st.session_state["resumen_operativo"] or st.session_state["traza_agentes"]:
                with st.container(border=True):
                    if st.session_state["resumen_operativo"]:
                        st.markdown(f"**Resumen claro:** {st.session_state['resumen_operativo']}")
                    fuentes_unicas = list(dict.fromkeys(f["fuente"] for f in active_rag))
                    st.info(
                        f"**Normas oficiales consultadas ({len(active_rag)}):** "
                        + " · ".join(fuentes_unicas)
                    )
                    traza = st.session_state["traza_agentes"]
                    if traza:
                        t1, t2, t3 = st.columns(3)
                        t1.markdown(f"**1. Protección de datos y normas**\n\n{traza['ciber_sanitizador']}")
                        t2.markdown(f"**2. Lectura de mensajes y fotos**\n\n{traza['extractor_multimodal']}")
                        t3.markdown(f"**3. Cálculo de tiempos y costos**\n\n{traza['orquestador_riesgos']}")

            # Gráfico simple de días disponibles vs faltantes
            items = eval_ice["items_priorizados"]
            st.subheader("¿Cuánto tiempo queda antes de que empiece cada trabajo?")
            st.caption("En números negativos = ya falta tiempo para conseguirlo y puede parar la obra. En positivos = todavía hay margen.")
            df_chart = pd.DataFrame(
                [{"Trabajo": it["actividad"], "Días de margen": it["holgura"]} for it in items]
            ).set_index("Trabajo")
            st.bar_chart(df_chart, horizontal=True)

            # Lista de problemas por orden de urgencia
            st.subheader("2. Lista de problemas por orden de urgencia")
            st.caption("Marca los avisos que quieres enviar al equipo; tú decides qué aprobar al final.")
            approved_set: Set[str] = set(st.session_state["approved_ids"])
            rfi_edits: Dict[str, str] = dict(st.session_state["rfi_edits"])

            for idx, item in enumerate(items, 1):
                item_id = item["id"]
                estado_txt = SEMAFORO_LABELS.get(item["semaforo"], item["semaforo"])
                cat_txt = CATEGORY_LABELS.get(item["categoria"], item["categoria"])
                with st.container(border=True):
                    top_c1, top_c2 = st.columns([8, 2])
                    checked = top_c1.checkbox(
                        f"#{idx} [{estado_txt}] {item['actividad']} · {cat_txt} · Encargado: {item['responsable']} · Resolver antes de: {item['fecha_limite_gestion']}",
                        value=(item_id in approved_set),
                        key=f"chk_{item_id}",
                    )
                    if checked:
                        approved_set.add(item_id)
                    else:
                        approved_set.discard(item_id)

                    top_c2.markdown(
                        f"**{item['holgura']:+d} días de margen**  \nRiesgo: `S/ {item['costo_riesgo_soles']:,}`"
                    )

                    with st.expander("Ver detalle, norma oficial y editar mensaje para enviar"):
                        st.write(item["descripcion"])
                        frag = find_fragment_by_id(item.get("norma_id"))
                        if item.get("norma_fuente") or frag:
                            fuente_txt = item.get("norma_fuente") or frag["fuente"]
                            sec_txt = item.get("norma_seccion") or frag["seccion"]
                            st.info(
                                f"**Respaldo en norma oficial:** {fuente_txt} — {sec_txt}\n\n"
                                + (frag["contenido"] if frag else "")
                            )
                            if frag and frag.get("url_oficial"):
                                st.markdown(f"[Ver norma oficial]({frag['url_oficial']})")

                        edited_rfi = st.text_area(
                            "Mensaje listo para enviar al encargado (puedes editarlo):",
                            value=rfi_edits.get(item_id, item["borrador_accion"]),
                            key=f"edit_{item_id}",
                            height=80,
                        )
                        rfi_edits[item_id] = edited_rfi

            st.session_state["approved_ids"] = approved_set
            st.session_state["rfi_edits"] = rfi_edits

            # Envío de alertas + Descarga + Acta con QR
            st.subheader("3. Enviar alerta al equipo y guardar Acta con QR")
            seleccionados = [it for it in items if it["id"] in approved_set] or items[:3]
            resumen_lines = [
                f"ALERTA DE OBRA (ObraLab Guard) — Avance seguro: {kpis['ppc_proyectado']}% | Dinero en riesgo: S/ {kpis['exposicion_economica_soles']:,}",
                "",
            ]
            for i, it in enumerate(seleccionados, 1):
                accion_txt = rfi_edits.get(it["id"], it["borrador_accion"])
                est_txt = SEMAFORO_LABELS.get(it["semaforo"], it["semaforo"])
                resumen_lines.append(
                    f"{i}. [{est_txt}] {it['actividad']} (Margen {it['holgura']} días · Resolver antes de {it['fecha_limite_gestion']}) -> {it['responsable']}: {accion_txt}"
                )
            alerta_texto = "\n".join(resumen_lines)

            chat_id_input = st.text_input(
                "Chat o grupo de Telegram (opcional):",
                placeholder="-100123456789 o @mi_grupo_obra",
            )

            a1, a2, a3, a4 = st.columns(4)
            if a1.button("Enviar alerta por Telegram", type="primary", use_container_width=True):
                res_tg = dispatch_telegram_alert(chat_id_input, alerta_texto, telegram_token)
                st.session_state["ultimo_despacho"] = res_tg

            wa_url = f"https://wa.me/?text={urllib.parse.quote(alerta_texto)}"
            a2.link_button("Enviar por WhatsApp", wa_url, use_container_width=True)

            md_out = build_ice_markdown(eval_ice, rfi_edits, approved_set, date.today())
            a3.download_button(
                "Descargar resumen (.md)",
                data=md_out,
                file_name=f"Resumen_Obra_{date.today().strftime('%Y%m%d')}.md",
                mime="text/markdown",
                use_container_width=True,
            )

            if a4.button("Generar Acta Oficial con QR", use_container_width=True):
                dossier = {
                    "ppc_proyectado_pct": kpis["ppc_proyectado"],
                    "exposicion_economica_soles": kpis["exposicion_economica_soles"],
                    "restricciones_criticas": kpis["criticas"],
                    "acciones_aprobadas": [
                        {
                            "actividad": it["actividad"],
                            "categoria": it["categoria"],
                            "fecha_limite": it["fecha_limite_gestion"],
                            "holgura_dias": it["holgura"],
                            "riesgo_soles": it["costo_riesgo_soles"],
                            "accion": rfi_edits.get(it["id"], it["borrador_accion"]),
                        }
                        for it in seleccionados
                    ],
                    "issued_at": datetime.now(timezone.utc).isoformat(),
                }
                sha_hash = compute_sha256(dossier)
                qr_bytes = generate_qr_png_bytes(
                    {"sistema": "ObraLab-Guard", "sha256": sha_hash, "fecha": dossier["issued_at"]}
                )
                st.session_state["sealed_acta"] = {
                    "dossier": dossier,
                    "hash": sha_hash,
                    "qr": qr_bytes,
                }
                st.success(
                    f"Acta guardada con código único ({sha_hash[:12]}…) y QR oficial. Revisa la pestaña '2. Verificar Acta con QR'."
                )

            if "ultimo_despacho" in st.session_state:
                desp = st.session_state["ultimo_despacho"]
                if desp["delivered"]:
                    st.success(desp["message"])
                elif desp["ok"]:
                    st.info(desp["message"])
                    st.code(desp["sanitized"], language="text")
                else:
                    st.error(desp["message"])

# ==============================================================================
# TAB 2: VERIFICAR ACTA CON QR
# ==============================================================================
with tab2:
    st.subheader("Comprobar si el Acta de Obra es original")
    st.caption(
        "Si alguien cambia aunque sea un número del reporte después de guardarlo, el código QR y el sello dejan de coincidir al instante."
    )

    if "sealed_acta" not in st.session_state:
        st.info(
            "Todavía no has guardado un acta. Ve a '1. Revisar Obra y Alertas' y presiona 'Generar Acta Oficial con QR'."
        )
    else:
        sealed = st.session_state["sealed_acta"]
        vc1, vc2 = st.columns([3, 7])
        vc1.image(sealed["qr"], caption="Código QR del acta oficial", width=210)
        vc2.markdown("**Código único del documento original:**")
        vc2.code(sealed["hash"], language="text")

        ppc_original = float(sealed["dossier"]["ppc_proyectado_pct"])
        ppc_prueba = vc2.number_input(
            "Prueba cambiando el % de avance seguro para ver si el sistema detecta la alteración:",
            min_value=0.0,
            max_value=100.0,
            value=ppc_original,
            step=1.0,
        )
        test_doc = copy.deepcopy(sealed["dossier"])
        test_doc["ppc_proyectado_pct"] = ppc_prueba
        recalc_hash = compute_sha256(test_doc)

        if recalc_hash == sealed["hash"]:
            vc2.success("DOCUMENTO ORIGINAL — Nadie ha modificado los datos del acta.")
        else:
            vc2.error(
                f"DOCUMENTO ALTERADO — Alguien cambió los números del acta. Nuevo código detectado: {recalc_hash}"
            )
