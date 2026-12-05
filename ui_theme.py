"""
Capa visual fiel a previsualizaci_n_obralab_guard_ui_ux.html para Streamlit Cloud:
- Carga assets/styles.css
- Inyecta el <canvas> exacto de edificios isométricos 2D (Obsidiana + Cobalto + Ámbar) en pantalla completa
- Inyecta el efecto de scroll en la tipografía ObraLab + navegación suave hacia las pestañas
- Renderiza la portada abierta (navbar + emblema + ObraLab + botones + pie 3 columnas con @ObraLab_bot)
"""

from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components


_LOGO_SVG_NAV = (
    '<svg class="ol-brand-svg" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<defs><linearGradient id="olNavGrad" x1="4" y1="3" x2="32" y2="33" gradientUnits="userSpaceOnUse">'
    '<stop offset="0%" stop-color="#60A5FA"/><stop offset="100%" stop-color="#2563EB"/>'
    '</linearGradient></defs>'
    '<path d="M18 2.5L31 9.5V22.5L18 33.5L5 22.5V9.5L18 2.5Z" fill="#0A101D" stroke="url(#olNavGrad)" stroke-width="2.2" stroke-linejoin="round"/>'
    '<path d="M13 11.5V23H23.5" stroke="#F8FAFC" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
    '<path d="M18.5 11.5H23.5V16.5" stroke="#60A5FA" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="24" cy="11" r="2.2" fill="#F59E0B"/>'
    '</svg>'
)

_LOGO_SVG_BADGE = (
    '<svg width="20" height="20" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<path d="M18 2.5L31 9.5V22.5L18 33.5L5 22.5V9.5L18 2.5Z" fill="#0A101D" stroke="#60A5FA" stroke-width="2.4" stroke-linejoin="round"/>'
    '<path d="M13 11.5V23H23.5" stroke="#FFFFFF" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="24" cy="11" r="2.4" fill="#F59E0B"/>'
    '</svg>'
)

_RUNTIME_SCRIPT = r"""
<script>
(function () {
  try {
    const parentWin = window.parent;
    const parentDoc = parentWin.document;
    if (!parentDoc || !parentDoc.body) return;

    // Limpia instancias previas en cada rerun de Streamlit para evitar fugas
    if (typeof parentWin.__obralabCleanup === "function") {
      try { parentWin.__obralabCleanup(); } catch (_) {}
    }

    const cleanups = [];

    // 1. Canvas full-screen de edificios isométricos + velo lineal exacto del preview
    let canvas = parentDoc.getElementById("buildings-bg-canvas");
    if (!canvas) {
      canvas = parentDoc.createElement("canvas");
      canvas.id = "buildings-bg-canvas";
      canvas.setAttribute("aria-hidden", "true");
      Object.assign(canvas.style, {
        position: "fixed",
        inset: "0",
        width: "100vw",
        height: "100vh",
        pointerEvents: "none",
        zIndex: "0",
      });
      parentDoc.body.prepend(canvas);
    }

    let veil = parentDoc.getElementById("obralab-bg-veil");
    if (!veil) {
      veil = parentDoc.createElement("div");
      veil.id = "obralab-bg-veil";
      veil.setAttribute("aria-hidden", "true");
      Object.assign(veil.style, {
        position: "fixed",
        inset: "0",
        width: "100vw",
        height: "100vh",
        pointerEvents: "none",
        zIndex: "1",
        background:
          "linear-gradient(180deg, rgba(7, 11, 18, 0.50) 0%, rgba(7, 11, 18, 0.72) 55%, rgba(7, 11, 18, 0.93) 100%)",
      });
      canvas.insertAdjacentElement("afterend", veil);
    }

    const ctx = canvas.getContext("2d");
    const prefersReduced =
      parentWin.matchMedia &&
      parentWin.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let width = 0;
    let height = 0;
    let dpr = 1;
    let buildings = [];
    let bgRafId = null;
    const tileW = 76;
    const tileH = 38;

    function buildCityGrid() {
      dpr = Math.min(parentWin.devicePixelRatio || 1, 2);
      width = parentWin.innerWidth;
      height = parentWin.innerHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      buildings = [];
      const cols = Math.ceil(width / tileW) + 4;
      const rows = Math.ceil((height + 240) / (tileH * 0.52)) + 6;

      for (let r = -3; r < rows; r++) {
        for (let c = -2; c < cols; c++) {
          const offsetX = r % 2 === 0 ? 0 : tileW / 2;
          const cx = c * tileW + offsetX;
          const cy = r * (tileH * 0.56);

          const seed = Math.abs(Math.sin(r * 12.9898 + c * 78.233) * 43758.5453) % 1;
          const styleType = seed < 0.44 ? "cobalt" : seed < 0.88 ? "obsidian" : "amber";

          buildings.push({
            cx,
            cy,
            baseH: 22 + seed * 36,
            ampH: 24 + ((seed * 17) % 1) * 54,
            speed: 0.0005 + ((seed * 31) % 1) * 0.0005,
            phase: r * 0.42 + c * 0.58 + seed * Math.PI * 2,
            styleType,
            floorsGap: 11,
            hasSpire: seed > 0.8,
          });
        }
      }
    }

    function drawBuilding(b, time) {
      const wave = prefersReduced ? 0.5 : (Math.sin(time * b.speed + b.phase) + 1) * 0.5;
      const h = b.baseH + wave * b.ampH;
      const hw = tileW * 0.44;
      const hh = tileH * 0.44;
      const x = b.cx;
      const y = b.cy;

      let topFill, leftFill, rightFill, edgeStroke, winColor;
      if (b.styleType === "cobalt") {
        topFill = "rgba(59, 130, 246, 0.34)";
        leftFill = "rgba(30, 58, 138, 0.48)";
        rightFill = "rgba(23, 37, 84, 0.66)";
        edgeStroke = "rgba(147, 197, 253, 0.28)";
        winColor = "rgba(191, 219, 254, 0.22)";
      } else if (b.styleType === "amber") {
        topFill = "rgba(245, 158, 11, 0.28)";
        leftFill = "rgba(51, 41, 28, 0.56)";
        rightFill = "rgba(28, 25, 23, 0.74)";
        edgeStroke = "rgba(251, 191, 36, 0.30)";
        winColor = "rgba(253, 230, 138, 0.24)";
      } else {
        topFill = "rgba(148, 163, 184, 0.18)";
        leftFill = "rgba(30, 41, 59, 0.58)";
        rightFill = "rgba(15, 23, 42, 0.78)";
        edgeStroke = "rgba(100, 116, 139, 0.22)";
        winColor = "rgba(203, 213, 225, 0.12)";
      }

      // Cara izquierda
      ctx.beginPath();
      ctx.moveTo(x - hw, y - h);
      ctx.lineTo(x, y + hh - h);
      ctx.lineTo(x, y + hh);
      ctx.lineTo(x - hw, y);
      ctx.closePath();
      ctx.fillStyle = leftFill;
      ctx.fill();
      ctx.strokeStyle = edgeStroke;
      ctx.lineWidth = 0.8;
      ctx.stroke();

      // Cara derecha
      ctx.beginPath();
      ctx.moveTo(x + hw, y - h);
      ctx.lineTo(x, y + hh - h);
      ctx.lineTo(x, y + hh);
      ctx.lineTo(x + hw, y);
      ctx.closePath();
      ctx.fillStyle = rightFill;
      ctx.fill();
      ctx.stroke();

      // Pisos / ventanales arquitectónicos
      ctx.strokeStyle = winColor;
      ctx.lineWidth = 1.1;
      for (let fy = 12; fy < h - 8; fy += b.floorsGap) {
        ctx.beginPath();
        ctx.moveTo(x - hw + 4, y - h + fy + 2);
        ctx.lineTo(x - 3, y + hh - h + fy - 1);
        ctx.moveTo(x + 3, y + hh - h + fy - 1);
        ctx.lineTo(x + hw - 4, y - h + fy + 2);
        ctx.stroke();
      }

      // Azotea / techo
      ctx.beginPath();
      ctx.moveTo(x, y - hh - h);
      ctx.lineTo(x + hw, y - h);
      ctx.lineTo(x, y + hh - h);
      ctx.lineTo(x - hw, y - h);
      ctx.closePath();
      ctx.fillStyle = topFill;
      ctx.fill();
      ctx.strokeStyle = edgeStroke;
      ctx.lineWidth = 1;
      ctx.stroke();

      // Antena en edificios altos
      if (b.hasSpire && h > 58) {
        ctx.beginPath();
        ctx.moveTo(x, y - h);
        ctx.lineTo(x, y - h - 14);
        ctx.strokeStyle = "rgba(147, 197, 253, 0.42)";
        ctx.lineWidth = 1;
        ctx.stroke();
      }
    }

    function renderLoop(time) {
      if (!ctx) return;
      ctx.fillStyle = "#070B12";
      ctx.fillRect(0, 0, width, height);
      for (let i = 0; i < buildings.length; i++) {
        drawBuilding(buildings[i], time);
      }
      if (!prefersReduced) {
        bgRafId = parentWin.requestAnimationFrame(renderLoop);
      }
    }

    parentWin.addEventListener("resize", buildCityGrid);
    cleanups.push(() => parentWin.removeEventListener("resize", buildCityGrid));
    cleanups.push(() => { if (bgRafId) parentWin.cancelAnimationFrame(bgRafId); });

    buildCityGrid();
    bgRafId = parentWin.requestAnimationFrame(renderLoop);

    // 2. Efecto scroll en tipografía ObraLab (compatible con el scroll interno de Streamlit)
    let targetP = 0;
    let currentP = 0;
    let scrollRafId = null;

    function getScrollTop() {
      const mainEl = parentDoc.querySelector('[data-testid="stMain"]');
      const appView = parentDoc.querySelector('[data-testid="stAppViewContainer"]');
      return Math.max(
        parentWin.scrollY || 0,
        parentDoc.documentElement ? parentDoc.documentElement.scrollTop : 0,
        mainEl ? mainEl.scrollTop : 0,
        appView ? appView.scrollTop : 0
      );
    }

    function tickScroll() {
      const titleEl = parentDoc.getElementById("obralab-scroll-title");
      currentP += (targetP - currentP) * 0.16;
      if (Math.abs(targetP - currentP) < 0.001) {
        currentP = targetP;
        scrollRafId = null;
      } else {
        scrollRafId = parentWin.requestAnimationFrame(tickScroll);
      }
      if (titleEl) {
        titleEl.style.setProperty("--sp", currentP.toFixed(4));
      }
    }

    function onAnyScroll() {
      if (prefersReduced) return;
      const heroEl = parentDoc.getElementById("inicio-hero");
      const heroH = Math.max(heroEl ? heroEl.offsetHeight : 0, parentWin.innerHeight || 700);
      targetP = Math.min(1, Math.max(0, getScrollTop() / (heroH * 0.65)));
      if (!scrollRafId) {
        scrollRafId = parentWin.requestAnimationFrame(tickScroll);
      }
    }

    const scrollTargets = [
      parentWin,
      parentDoc.querySelector('[data-testid="stMain"]'),
      parentDoc.querySelector('[data-testid="stAppViewContainer"]'),
    ].filter(Boolean);

    scrollTargets.forEach((el) => {
      el.addEventListener("scroll", onAnyScroll, { passive: true });
      cleanups.push(() => el.removeEventListener("scroll", onAnyScroll));
    });
    cleanups.push(() => { if (scrollRafId) parentWin.cancelAnimationFrame(scrollRafId); });
    onAnyScroll();

    // 3. Scroll suave en anclas y salto directo a pestañas desde la barra superior
    function onDocClick(e) {
      const link = e.target && e.target.closest ? e.target.closest("a[data-ol-anchor]") : null;
      if (!link) return;
      e.preventDefault();
      const targetId = link.getAttribute("data-ol-anchor");
      const tabIdx = link.getAttribute("data-ol-tab");
      if (tabIdx !== null && tabIdx !== "") {
        const tabs = parentDoc.querySelectorAll('.stTabs [data-baseweb="tab"]');
        const idx = parseInt(tabIdx, 10);
        if (tabs[idx]) tabs[idx].click();
      }
      const targetEl = parentDoc.getElementById(targetId);
      if (targetEl) {
        targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }

    parentDoc.addEventListener("click", onDocClick);
    cleanups.push(() => parentDoc.removeEventListener("click", onDocClick));

    parentWin.__obralabCleanup = () => {
      cleanups.forEach((fn) => { try { fn(); } catch (_) {} });
    };
  } catch (_) {}
})();
</script>
"""


def inject_theme() -> None:
    """Inyecta assets/styles.css y activa el canvas full-screen + motor de scroll."""
    css_file = Path(__file__).parent / "assets" / "styles.css"
    if css_file.exists():
        st.markdown(
            f"<style>{css_file.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )
    st.markdown('<div class="obralab-runtime-marker"></div>', unsafe_allow_html=True)
    components.html(_RUNTIME_SCRIPT, height=0, width=0)


def render_landing_hero() -> None:
    """Renderiza la portada abierta idéntica a previsualizaci_n_obralab_guard_ui_ux.html."""
    chars = [
        ("O", 0, "-24px", "-14px", "-5deg", False),
        ("b", 1, "-16px", "10px", "-2.5deg", False),
        ("r", 2, "-8px", "-12px", "-1deg", False),
        ("a", 3, "0px", "8px", "0deg", False),
        ("L", 4, "8px", "-12px", "1deg", True),
        ("a", 5, "16px", "10px", "2.5deg", True),
        ("b", 6, "24px", "-14px", "5deg", True),
    ]
    spans = "".join(
        f'<span class="ol-char{" lab-accent" if is_lab else ""}" '
        f'style="--i:{i};--dx:{dx};--dy:{dy};--rot:{rot};">{ch}</span>'
        for ch, i, dx, dy, rot, is_lab in chars
    )

    hero_html = (
        '<section id="inicio-hero" class="obralab-hero-section">'
        '<div class="ol-navbar">'
        f'<a href="#inicio-hero" data-ol-anchor="inicio-hero" class="ol-brand-link">{_LOGO_SVG_NAV}'
        '<span class="ol-brand-name">Obra<span>Lab</span></span></a>'
        '<div class="ol-nav-links">'
        '<a href="#panel-obra" data-ol-anchor="panel-obra" data-ol-tab="0">Fiscalización</a>'
        '<a href="#panel-obra" data-ol-anchor="panel-obra" data-ol-tab="1">Acta QR y SHA-256</a>'
        '<a href="#panel-obra" data-ol-anchor="panel-obra" data-ol-tab="2">Marco Legal RAG</a>'
        '</div>'
        '<div class="ol-nav-right">'
        '<a href="https://t.me/ObraLab_bot?start=campo" target="_blank" rel="noopener noreferrer" class="ol-bot-pill">'
        '<span class="ol-live-dot"></span><span>@ObraLab_bot</span></a>'
        '<a href="#panel-obra" data-ol-anchor="panel-obra" class="ol-nav-cta">Abrir Panel ↓</a>'
        '</div>'
        '</div>'
        '<div class="ol-hero-center">'
        '<div class="obralab-title-wrap">'
        f'<div id="obralab-scroll-title" class="obralab-scroll-title" role="heading" aria-level="1" aria-label="ObraLab">{spans}</div>'
        '</div>'
        '<p class="ol-hero-subtitle">'
        'Contrasta la fotografía real de obra pública contra el avance reportado, anonimiza al veedor con DLP y sella actas verificables con SHA-256 y QR.'
        '</p>'
        '<div class="ol-hero-ctas">'
        '<a href="#panel-obra" data-ol-anchor="panel-obra" class="ol-cta-primary">'
        '<span>Iniciar Fiscalización</span><span class="ol-nudge">↓</span></a>'
        '<a href="https://t.me/ObraLab_bot?start=campo" target="_blank" rel="noopener noreferrer" class="ol-cta-amber">'
        '<span>Abrir @ObraLab_bot</span><span style="color:#FBBF24;">→</span></a>'
        '</div>'
        '</div>'
        '<div class="ol-hero-footer">'
        '<div class="ol-bot-card">'
        '<div><div class="ol-bot-card-kicker">Bot de Veeduría</div>'
        '<div class="ol-bot-card-title">Envía fotos o reportes</div></div>'
        '<a href="https://t.me/ObraLab_bot?start=campo" target="_blank" rel="noopener noreferrer" class="ol-bot-card-btn">@ObraLab_bot →</a>'
        '</div>'
        '<a href="#panel-obra" data-ol-anchor="panel-obra" class="ol-scroll-hint">'
        '<span>Scrollea para animar ObraLab</span><span class="ol-nudge" style="color:#FBBF24;">↓</span></a>'
        '<div class="ol-footer-tags"><span>DLP · OWASP LLM01</span><span>RAG · SHA-256</span></div>'
        '</div>'
        '</section>'
        '<div id="panel-obra" class="ol-workspace-divider">'
        '<div><div class="ol-ws-kicker">EJE 4 · GOBERNANZA EN OBRA PÚBLICA</div>'
        '<div class="ol-ws-title">Fiscalización y Control Ciudadano</div></div>'
        '<a href="#inicio-hero" data-ol-anchor="inicio-hero" class="ol-back-top">↑ Portada ObraLab</a>'
        '</div>'
    )

    st.markdown(hero_html, unsafe_allow_html=True)