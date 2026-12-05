"""
Capa visual modular de ObraLab Guard:
- Carga assets/styles.css
- Genera 81 edificios isométricos 3D (9x9) con techos y fachadas unidos geométricamente
- Renderiza portada abierta a pantalla completa con logo ObraLab, scroll reactivo y @ObraLab_bot
"""

from pathlib import Path
import streamlit as st


def _build_full_city_html() -> str:
    """Genera 81 edificios esbeltos (9x9) cubriendo 100% de desktop y 1024x1920."""
    palette_cycle = ("steel", "blue", "steel", "steel", "blue", "steel", "cyber", "steel", "blue")
    towers = []

    idx = 0
    for row in range(9):
        for col in range(9):
            x = 45 + col * 205 + (18 if row % 2 else 0)
            y = 45 + row * 205 + (14 if col % 2 else 0)
            w = 66 + ((idx * 11) % 16)
            d = 66 + ((idx * 17) % 16)
            h = 220 + ((idx * 23) % 70)
            z_min = -185 - ((idx * 13) % 40)
            z_max = 15 - ((idx * 19) % 55)
            dur = round(5.2 + ((idx * 7) % 26) * 0.12, 2)
            delay = round(-((idx * 17) % 60) * 0.11, 2)
            kind = palette_cycle[(row * 2 + col) % len(palette_cycle)]

            towers.append(
                f'<div class="bldg bldg-{kind}" '
                f'style="--x:{x}px;--y:{y}px;--w:{w}px;--d:{d}px;--h:{h}px;'
                f'--z-min:{z_min}px;--z-max:{z_max}px;--dur:{dur}s;--delay:{delay}s;">'
                '<div class="face f-top"></div>'
                '<div class="face f-left"></div>'
                '<div class="face f-right"></div>'
                '</div>'
            )
            idx += 1

    return (
        '<div class="obralab-city-bg" aria-hidden="true">'
        '<div class="iso-city-stage">'
        f'{"".join(towers)}'
        '</div>'
        '<div class="city-veil"></div>'
        '</div>'
    )


def _logo_svg(size: int) -> str:
    """Emblema geométrico compacto de ObraLab (escudo octogonal + L estructural + punto DLP)."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 48 48" fill="none" '
        'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        '<polygon points="15,4 33,4 44,15 44,33 33,44 15,44 4,33 4,15" '
        'fill="rgba(37,99,235,0.24)" stroke="#38BDF8" stroke-width="2.2"/>'
        '<path d="M17 14V32H31" stroke="#F8FAFC" stroke-width="3.4" '
        'stroke-linecap="square" stroke-linejoin="miter"/>'
        '<path d="M23 14V26H31" stroke="#7DD3FC" stroke-width="2" stroke-linecap="square"/>'
        '<rect x="29" y="13" width="5" height="5" fill="#10B981"/>'
        '</svg>'
    )


def inject_theme() -> None:
    """Inyecta assets/styles.css y el skyline de edificios 3D en pantalla completa."""
    css_file = Path(__file__).parent / "assets" / "styles.css"
    if css_file.exists():
        st.markdown(
            f"<style>{css_file.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )

    st.markdown(_build_full_city_html(), unsafe_allow_html=True)


def render_landing_hero() -> None:
    """Renderiza portada abierta (sin caja) con logo ObraLab, scroll reactivo y @ObraLab_bot."""
    letters = [
        ("O", False),
        ("b", False),
        ("r", False),
        ("a", False),
        ("L", True),
        ("a", True),
        ("b", True),
    ]
    wordmark_spans = "".join(
        f'<span class="ol-char{" accent-lab" if is_lab else ""}" style="--i:{i};">{ch}</span>'
        for i, (ch, is_lab) in enumerate(letters)
    )

    hero_html = (
        '<section class="obralab-hero-stage">'
        '<div class="hero-topbar">'
        f'<div class="hero-brand-mini">{_logo_svg(26)}<span>ObraLab</span></div>'
        '<a class="hero-bot-chip" href="https://t.me/ObraLab_bot?start=campo" target="_blank" rel="noopener">'
        '<span class="live-dot"></span>@ObraLab_bot activo'
        '</a>'
        '</div>'
        '<div class="hero-center">'
        f'<div class="hero-logo-mark">{_logo_svg(44)}</div>'
        '<div class="hero-kicker">CONSTRUTHON 2026 · CONTROL VDC &amp; CIBER-INTEGRIDAD</div>'
        f'<div class="obralab-wordmark" role="heading" aria-level="1">{wordmark_spans}</div>'
        '<p class="hero-subtitle">'
        'Decisiones de campo priorizadas con impacto en Soles, normativa pública verificada '
        'y protección DLP preventiva antes de consultar la IA.'
        '</p>'
        '<div class="hero-actions">'
        '<a class="hero-btn-primary" href="#panel-obra">'
        'Ingresar al Centro de Decisiones <span class="hero-arrow">↓</span>'
        '</a>'
        '<a class="hero-btn-secondary" href="https://t.me/ObraLab_bot?start=campo" target="_blank" rel="noopener">'
        'Abrir @ObraLab_bot'
        '</a>'
        '</div>'
        '</div>'
        '<div class="hero-footer-strip">'
        '<span><strong>DLP</strong> · Protección PII preventiva</span>'
        '<span><strong>RAG</strong> · RNE / MTC / MEF solo lectura</span>'
        '<span><strong>SHA-256 + QR</strong> · Actas verificables</span>'
        '</div>'
        '</section>'
        '<div id="panel-obra" class="workspace-anchor"></div>'
    )

    st.markdown(hero_html, unsafe_allow_html=True)