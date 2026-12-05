"""
ObraLab Guard — Versión Python para Streamlit Cloud (ConstruThon 2026)
Centro de Decisiones de Obra · RAG Normativo Solo Lectura · Ciber-Integridad SHA-256 + QR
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
    evaluar_rubrica_construthon,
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
    OFFICIAL_SOURCES_CATALOG,
    READ_ONLY_NORMATIVE_BASE,
    build_rag_prompt_block,
    find_fragment_by_id,
    retrieve_normative_fragments,
)
from ui_theme import inject_theme, render_landing_hero


def obtener_secreto(nombre: str) -> str:
    try:
        if nombre in st.secrets:
            return str(st.secrets[nombre])
    except Exception:
        pass
    return os.getenv(nombre, "")

from ui_theme import inject_theme, render_landing_hero
st.set_page_config(
    page_title="ObraLab Guard | Centro de Decisiones de Obra",
    page_icon="🏗️",
    layout="wide",
)

# Inyecta assets/styles.css + fondo arquitectónico isométrico 3D animado
inject_theme()

# Estado inicial
if "scenario" not in st.session_state:
    st.session_state["scenario"] = "obra"
if "texto_ice" not in st.session_state:
    st.session_state["texto_ice"] = TEXTO_DEMO_OBRA.strip()
if "restricciones_actuales" not in st.session_state:
    st.session_state["restricciones_actuales"] = fallback_demo(date.today(), "obra")
if "resumen_operativo" not in st.session_state:
    st.session_state["resumen_operativo"] = (
        "Escenario inicial listo: 4 frentes presentan déficit de holgura frente al tiempo de gestión requerido, comprometiendo vaciados e izajes de la semana."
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
# BARRA LATERAL: ESCENARIOS Y PARÁMETROS DETERMINISTAS
# ==============================================================================
with st.sidebar:
    st.header("Parámetros de Control en Vivo")
    st.caption("Ajuste plazos y costo de cuadrilla parada; el riesgo en Soles y PPC se recalculan al instante.")

    costo_diario = st.slider(
        "Costo diario por frente parado (S/):",
        min_value=500,
        max_value=10000,
        value=DEFAULT_DAILY_DELAY_COST_SOLES,
        step=100,
    )

    actividades_totales = st.number_input(
        "Actividades totales del plan semanal:",
        min_value=1,
        max_value=100,
        value=ACTIVIDADES_DEMO_TOTAL,
    )

    st.markdown("**Lead Times por especialidad (días)**")
    lead_times_mod: Dict[str, int] = {}
    for cat, val in LEAD_TIMES_ESTANDAR.items():
        lead_times_mod[cat] = int(
            st.number_input(f"LT {cat}", min_value=1, max_value=30, value=val)
        )

    st.markdown("---")
    st.caption(
        "Secrets configurados en servidor: "
        + ("Gemini activo" if api_key_gemini else "Gemini en modo respaldo local")
        + " · "
        + ("Telegram Bot listo" if telegram_token else "Telegram en modo enlace/portapapeles")
    )

# Portada grande de entrada (logo SVG + nombre ObraLab Guard + ancla #panel-obra)
render_landing_hero()

tab1, tab2, tab3 = st.tabs([
    "1. Centro de Decisiones",
    "2. Escudo Ciber y QR",
    "3. Metodología y RAG Oficial",
])

# ==============================================================================
# TAB 1: CENTRO DE DECISIONES
# ==============================================================================
with tab1:
    # Marca para activar el efecto flotante de 5 segundos en los 3 escenarios
    st.markdown('<div class="scenario-marker"></div>', unsafe_allow_html=True)
    sc1, sc2, sc3 = st.columns(3)
    if sc1.button("01. Obra Edificación (WhatsApp)", use_container_width=True):
        st.session_state["scenario"] = "obra"
        st.session_state["texto_ice"] = TEXTO_DEMO_OBRA.strip()
        st.session_state["restricciones_actuales"] = fallback_demo(date.today(), "obra")
        st.session_state["resumen_operativo"] = (
            "Escenario Edificación: 4 restricciones bloquean el inicio semanal si no se liberan hoy planos, acero, permisos y grúa."
        )
        st.session_state["bloqueado_ciber"] = False
        st.session_state["traza_agentes"] = None
        st.session_state["rag_server"] = None
        st.session_state["triaje_res"] = None
        st.session_state["triaje_err"] = None
        st.session_state["approved_ids"] = {"item-0", "item-2"}
        st.session_state["rfi_edits"] = {}
        st.rerun()

    if sc2.button("02. Vaciado + Lluvia y Calidad", use_container_width=True):
        st.session_state["scenario"] = "concreto"
        st.session_state["texto_ice"] = TEXTO_DEMO_CONCRETO.strip()
        st.session_state["restricciones_actuales"] = fallback_demo(date.today(), "concreto")
        st.session_state["resumen_operativo"] = (
            "Escenario Vaciado + Calidad: arena saturada tras lluvia y reporte sin firma elevan riesgo de caída de f'c antes del vaciado de mañana."
        )
        st.session_state["bloqueado_ciber"] = False
        st.session_state["traza_agentes"] = None
        st.session_state["rag_server"] = None
        st.session_state["triaje_res"] = None
        st.session_state["triaje_err"] = None
        st.session_state["approved_ids"] = {"item-0"}
        st.session_state["rfi_edits"] = {}
        st.rerun()

    if sc3.button("03. Prueba Ataque Prompt Injection", use_container_width=True):
        st.session_state["scenario"] = "inyeccion"
        st.session_state["texto_ice"] = TEXTO_DEMO_INYECCION.strip()
        st.session_state["restricciones_actuales"] = []
        st.session_state["resumen_operativo"] = ""
        st.session_state["bloqueado_ciber"] = False
        st.session_state["traza_agentes"] = None
        st.session_state["rag_server"] = None
        st.session_state["triaje_res"] = None
        st.session_state["triaje_err"] = None
        st.session_state["rfi_edits"] = {}
        st.rerun()

    texto_ice = st.text_area(
        "Reporte Crudo de Campo (WhatsApp, Correos, Actas):",
        key="texto_ice",
        height=165,
    )
    archivo_adjunto = st.file_uploader(
        "Adjuntar foto de falla en obra, plano o PDF de ensayo (opcional, máx. 10 MB):",
        type=["pdf", "png", "jpg", "jpeg", "webp"],
    )

    live_dlp = proteger(texto_ice)
    active_rag = (
        st.session_state["rag_server"]
        if st.session_state["rag_server"] is not None
        else retrieve_normative_fragments(live_dlp["texto_sanitizado"], limit=5)
    )
    st.caption(
        f"DLP en tiempo real: {live_dlp['total_redacciones']} datos sensibles redactados · "
        + (
            "Alerta de inyección detectada"
            if live_dlp["alerta_inyeccion"]
            else "Sin inyección detectada"
        )
        + f" · RAG listo ({len(active_rag)} fragmentos oficiales)"
    )

    with st.expander("Ver aislamiento <normativa_oficial> + <datos_obra_no_confiables> (OWASP LLM01)"):
        st.code(build_rag_prompt_block(active_rag), language="xml")
        st.code(live_dlp["payload_aislado"], language="xml")

    col_btn1, col_btn2, col_btn3 = st.columns([2, 1.3, 1.2])
    if col_btn1.button("Analizar y priorizar con IA + RAG", type="primary", use_container_width=True):
        hoy = date.today()
        up_bytes = archivo_adjunto.getvalue() if archivo_adjunto else None
        up_mime = archivo_adjunto.type if archivo_adjunto else None
        up_name = archivo_adjunto.name if archivo_adjunto else ""
        hint = "concreto" if st.session_state["scenario"] == "concreto" else "obra"

        with st.spinner("Ejecutando Ciber-Sanitizador, RAG solo lectura y Agente Multimodal..."):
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

    if col_btn2.button("Triaje rápido IA", use_container_width=True):
        up_bytes = archivo_adjunto.getvalue() if archivo_adjunto else None
        up_mime = archivo_adjunto.type if archivo_adjunto else None
        with st.spinner("Clasificando riesgo..."):
            triaje_res, triaje_err = ejecutar_triaje_rapido(texto_ice, api_key_gemini, up_bytes, up_mime)
        st.session_state["triaje_res"] = triaje_res
        st.session_state["triaje_err"] = triaje_err

    if col_btn3.button("Recalcular muestra local", use_container_width=True):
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
            st.caption(f"Triaje rápido ({tr['model_used']}) · {tr['justificacion_breve']}")
            tc1, tc2, tc3, tc4 = st.columns(4)
            tc1.metric("Bloqueo crítico", "SÍ" if tr["es_bloqueo_critico"] else "NO", f"{tr['probabilidad_bloqueo_pct']}%")
            tc2.metric("Calidad concreto", "SÍ" if tr["incluye_calidad_concreto"] else "NO")
            tc3.metric("Especialidad", tr["categoria_dominante"].upper())
            tc4.metric("Severidad", f"{tr['severidad_0_a_3']:.2f} / 3.00")

    if st.session_state["bloqueado_ciber"]:
        rep = st.session_state["rep_seguridad"]
        st.error(
            f"**Ejecución bloqueada por Escudo Anti-Inyección** (patrón: `{rep['patron_inyeccion_detectado']}`). "
            "El sistema detuvo la consulta antes de invocar al modelo para proteger el PPC."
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

            # 4 KPIs ejecutivos
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("PPC Proyectado", f"{kpis['ppc_proyectado']}%", f"{kpis['actividades_base'] - kpis['actividades_criticas']} de {kpis['actividades_base']} viables")
            k2.metric("Restricciones Críticas", f"{kpis['criticas']}", f"{kpis['alertas']} en alerta")
            k3.metric("Capital en Riesgo", f"S/ {kpis['exposicion_economica_soles']:,}", "Sobrecosto estimado")
            k4.metric("Escudo Ciber-DLP", f"{rep_seg['total_redacciones']} protegidos", "PII y secretos redactados")

            if st.session_state["resumen_operativo"] or st.session_state["traza_agentes"]:
                with st.container(border=True):
                    if st.session_state["resumen_operativo"]:
                        st.markdown(f"**Resumen operativo:** {st.session_state['resumen_operativo']}")
                    st.info(
                        f"**RAG Solo Lectura ({len(active_rag)} fragmentos oficiales):** "
                        + " · ".join(f["id"] for f in active_rag)
                    )
                    traza = st.session_state["traza_agentes"]
                    if traza:
                        t1, t2, t3 = st.columns(3)
                        t1.markdown(f"**01. Ciber-Sanitizador + RAG**\n\n{traza['ciber_sanitizador']}")
                        t2.markdown(f"**02. Extractor Multimodal**\n\n{traza['extractor_multimodal']}")
                        t3.markdown(f"**03. Orquestador Determinista**\n\n{traza['orquestador_riesgos']}")

            # Gráfico de Holguras
            items = eval_ice["items_priorizados"]
            st.subheader("Holgura Operativa por Frente (Días)")
            df_chart = pd.DataFrame(
                [{"Actividad": it["actividad"], "Holgura (días)": it["holgura"]} for it in items]
            ).set_index("Actividad")
            st.bar_chart(df_chart, horizontal=True)

            # Matriz priorizada y aprobación humana
            st.subheader("2. Matriz Priorizada y Aprobación de RFIs")
            approved_set: Set[str] = set(st.session_state["approved_ids"])
            rfi_edits: Dict[str, str] = dict(st.session_state["rfi_edits"])

            for idx, item in enumerate(items, 1):
                item_id = item["id"]
                with st.container(border=True):
                    top_c1, top_c2 = st.columns([8, 2])
                    checked = top_c1.checkbox(
                        f"#{idx} [{item['semaforo']}] {item['actividad']} · {item['categoria']} · Resp: {item['responsable']} · Límite: {item['fecha_limite_gestion']}",
                        value=(item_id in approved_set),
                        key=f"chk_{item_id}",
                    )
                    if checked:
                        approved_set.add(item_id)
                    else:
                        approved_set.discard(item_id)

                    top_c2.markdown(
                        f"**{item['holgura']:+d} d holgura**  \nRiesgo: `S/ {item['costo_riesgo_soles']:,}`"
                    )

                    with st.expander("Detalle, cita normativa RAG y borrador RFI editable"):
                        st.write(item["descripcion"])
                        frag = find_fragment_by_id(item.get("norma_id"))
                        if item.get("norma_fuente") or frag:
                            fuente_txt = item.get("norma_fuente") or frag["fuente"]
                            sec_txt = item.get("norma_seccion") or frag["seccion"]
                            st.info(
                                f"**Sustento RAG ({item.get('norma_id') or frag['id']}):** {fuente_txt} — {sec_txt}\n\n"
                                + (frag["contenido"] if frag else "")
                            )
                            if frag and frag.get("url_oficial"):
                                st.markdown(f"[Abrir documento oficial]({frag['url_oficial']})")

                        edited_rfi = st.text_area(
                            "Borrador RFI / Acción editable para despacho:",
                            value=rfi_edits.get(item_id, item["borrador_accion"]),
                            key=f"edit_{item_id}",
                            height=80,
                        )
                        rfi_edits[item_id] = edited_rfi

            st.session_state["approved_ids"] = approved_set
            st.session_state["rfi_edits"] = rfi_edits

            # Acción automatizada + Descarga + Sellado SHA-256
            st.subheader("3. Acción Automatizada y Sello Criptográfico del Acta")
            seleccionados = [it for it in items if it["id"] in approved_set] or items[:3]
            resumen_lines = [
                f"ALERTA OBRA (ObraLab Guard) — PPC Proyectado: {kpis['ppc_proyectado']}% | Riesgo: S/ {kpis['exposicion_economica_soles']:,}",
                "",
            ]
            for i, it in enumerate(seleccionados, 1):
                accion_txt = rfi_edits.get(it["id"], it["borrador_accion"])
                resumen_lines.append(
                    f"{i}. [{it['semaforo']}] {it['actividad']} (Holgura {it['holgura']}d · Límite {it['fecha_limite_gestion']}) -> {it['responsable']}: {accion_txt}"
                )
            alerta_texto = "\n".join(resumen_lines)

            st.info(
                "Modo Campo (sin configuración): abre @ObraLab_bot desde tu celular para enviar "
                "reportes de texto, fotos de obra o PDFs con sanitización DLP y citas RAG."
            )
            tg_start_url = "https://t.me/ObraLab_bot?start=campo"
            tg_prefill_url = f"https://t.me/ObraLab_bot?text={urllib.parse.quote(alerta_texto[:900])}"

            b1, b2 = st.columns(2)
            b1.link_button(
                "Iniciar @ObraLab_bot en Telegram",
                tg_start_url,
                type="primary",
                use_container_width=True,
            )
            b2.link_button(
                "Abrir @ObraLab_bot con alerta precargada",
                tg_prefill_url,
                use_container_width=True,
            )
            chat_id_input = st.text_input(
                "Telegram Chat ID o @canal (opcional para envío directo por bot):",
                placeholder="-100123456789 o @mi_canal_obra",
            )
            a1, a2, a3, a4 = st.columns(4)
            if a1.button("Despachar alerta Telegram", use_container_width=True):
                res_tg = dispatch_telegram_alert(chat_id_input, alerta_texto, telegram_token)
                st.session_state["ultimo_despacho"] = res_tg

            wa_url = f"https://wa.me/?text={urllib.parse.quote(alerta_texto)}"
            a2.link_button("Enviar por WhatsApp", wa_url, use_container_width=True)

            md_out = build_ice_markdown(eval_ice, rfi_edits, approved_set, date.today())
            a3.download_button(
                "Exportar Acta (.md)",
                data=md_out,
                file_name=f"Acta_ICE_{date.today().strftime('%Y%m%d')}.md",
                mime="text/markdown",
                use_container_width=True,
            )
            if a4.button("Sellar Acta SHA-256 + QR", use_container_width=True):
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
                    f"Acta ICE sellada con SHA-256 ({sha_hash[:12]}…) y código QR. Revisa la pestaña '2. Escudo Ciber y QR'."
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
# TAB 2: ESCUDO CIBER Y VERIFICADOR SHA-256 / QR
# ==============================================================================
with tab2:
    st.subheader("Verificador de Integridad SHA-256 y Código QR")
    st.caption(
        "Cualquier modificación en el PPC proyectado, holguras o acciones aprobadas invalida el sello criptográfico de inmediato."
    )

    if "sealed_acta" not in st.session_state:
        st.info(
            "Aún no has sellado un acta. Ve a '1. Centro de Decisiones' y presiona 'Sellar Acta SHA-256 + QR'."
        )
    else:
        sealed = st.session_state["sealed_acta"]
        vc1, vc2 = st.columns([3, 7])
        vc1.image(sealed["qr"], caption="QR de verificación SHA-256", width=210)
        vc2.markdown("**Hash SHA-256 oficial emitido:**")
        vc2.code(sealed["hash"], language="text")

        ppc_original = float(sealed["dossier"]["ppc_proyectado_pct"])
        ppc_prueba = vc2.number_input(
            "Simular alteración del PPC Proyectado (%) en el acta recibida:",
            min_value=0.0,
            max_value=100.0,
            value=ppc_original,
            step=1.0,
        )
        test_doc = copy.deepcopy(sealed["dossier"])
        test_doc["ppc_proyectado_pct"] = ppc_prueba
        recalc_hash = compute_sha256(test_doc)

        if recalc_hash == sealed["hash"]:
            vc2.success("DOCUMENTO ÍNTEGRO — El hash SHA-256 coincide exactamente con el acta original.")
        else:
            vc2.error(
                f"ALERTA DE MANIPULACIÓN — El archivo fue alterado. Hash recalculado: {recalc_hash}"
            )

# ==============================================================================
# TAB 3: METODOLOGÍA Y RAG OFICIAL
# ==============================================================================
with tab3:
    with st.container(border=True):
        st.subheader("Evaluador de Rúbrica ConstruThon 2026 (Cuadro 2: 100 pts)")
        pitch_default = (
            "ObraLab Guard: Centro de Decisiones de Campo para construcción en Perú. Recibe reportes caóticos "
            "(WhatsApp, correos, fotos y PDFs de obra), aplica escudo DLP y barrera anti-inyección (OWASP LLM01), "
            "consulta una base RAG normativa en modo solo lectura (RNE GE.030, E.060, G.050, Manual MTC, Plan BIM Perú, ENIA 2026-2030, OWASP), "
            "calcula determinísticamente holguras, PPC y riesgo diario en Soles (S/), permite editar y aprobar RFIs, "
            "despacha alertas por WhatsApp/Telegram y sella el acta con SHA-256 y QR."
        )
        pitch_txt = st.text_area("Resumen de la propuesta a evaluar:", value=pitch_default, height=95)
        if st.button("Evaluar según rúbrica ConstruThon", type="primary"):
            with st.spinner("Evaluando frente a los 5 criterios oficiales..."):
                rub_res, rub_err = evaluar_rubrica_construthon(pitch_txt, api_key_gemini)
            st.session_state["rub_res"] = rub_res
            st.session_state["rub_err"] = rub_err

        if st.session_state.get("rub_err"):
            st.error(st.session_state["rub_err"])
        elif st.session_state.get("rub_res"):
            rr = st.session_state["rub_res"]
            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Puntaje Total", f"{rr['total_score']} / 100", rr["veredicto_global"])
            r2.metric("¿Innovadora?", "SÍ" if rr["es_innovadora"] else "NO")
            r3.metric("¿Realista en obra?", "SÍ" if rr["es_realista"] else "NO")
            r4.metric("¿Entendible en 5 min?", "SÍ" if rr["es_entendible"] else "NO")
            st.caption(
                f"Desglose ({rr['model_used']}): A={rr['criterio_a_problema_25']}/25 · "
                f"B={rr['criterio_b_producto_25']}/25 · C={rr['criterio_c_ia_15']}/15 · "
                f"D={rr['criterio_d_viabilidad_10']}/10 · E={rr['criterio_e_demo_25']}/25"
            )
            st.info(rr["observacion_critica"])

    m1, m2 = st.columns(2)
    with m1:
        with st.container(border=True):
            st.subheader("Arquitectura Híbrida Verificable")
            st.markdown(
                """
1. **Extractor Multimodal + RAG:** Lee mensajes, actas, fotos o PDFs e inyecta fragmentos curados en `<normativa_oficial>`.
2. **Motor Determinista (0% alucinación):** Holguras, fechas límite, PPC y exposición económica en Soles (`S/`) se calculan en Python determinista.
3. **Human-in-the-Loop:** El ingeniero edita cada RFI, selecciona acciones y sella el acta con SHA-256 + QR.
"""
            )
    with m2:
        with st.container(border=True):
            st.subheader("Cumplimiento ConstruThon 2026 (AECODE)")
            st.markdown(
                """
- **Permitido:** Normativa pública peruana oficial (MVCS, MTC, MEF, PCM/ANPD), guías abiertas (OWASP) y datos 100 % sintéticos.
- **Excluido:** Cero copias completas de normas comerciales de pago (NTP/ASTM/ISO 19650) y cero expedientes reales.
- **Seguridad OWASP LLM01/02/06:** Base `base_normativa.json` en modo solo lectura + DLP previo a Gemini.
"""
            )

    st.subheader(f"Fuentes Oficiales Permitidas ({len(OFFICIAL_SOURCES_CATALOG)} bloques)")
    cols_src = st.columns(3)
    for idx, src in enumerate(OFFICIAL_SOURCES_CATALOG):
        with cols_src[idx % 3]:
            with st.container(border=True):
                st.caption(f"{src['entidad']} · {src['bloque']}")
                st.markdown(f"**{src['fuente']}**")
                st.write(src["uso"])
                st.markdown(f"[Enlace oficial]({src['url']})")

    st.subheader(f"Fragmentos Indexados en Modo Solo Lectura ({len(READ_ONLY_NORMATIVE_BASE)})")
    busqueda_rag = st.text_input("Buscar norma, sección o tema (ej. E.060, humedad, OWASP):", "")
    q_low = busqueda_rag.strip().lower()
    for frag in READ_ONLY_NORMATIVE_BASE:
        hay = f"{frag['id']} {frag['fuente']} {frag['seccion']} {frag['tema']} {frag['contenido']}".lower()
        if q_low and q_low not in hay:
            continue
        with st.expander(f"{frag['id']} · {frag['fuente']} — {frag['tema']}"):
            st.caption(f"{frag['seccion']} | Dato: {frag['tipo_dato']}")
            st.write(frag["contenido"])
            st.markdown(f"[Fuente oficial]({frag['url_oficial']})")
