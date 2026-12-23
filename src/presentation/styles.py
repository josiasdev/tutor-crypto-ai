def get_styles(theme: str = "dark") -> str:
    """Retorna CSS minimo para componentes customizados, sem conflitar com o tema nativo do Streamlit."""
    is_dark = theme == "dark"
    muted = "#9FB0C9" if is_dark else "#475569"
    border = "#1F2F4A" if is_dark else "#D6E3F5"
    card_bg = "#111B2E" if is_dark else "#FFFFFF"

    return f"""
    <style>
    .block-container {{
        padding-top: 2rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 860px !important;
    }}
    /* Remove elementos padrao sem ocultar controles da sidebar */
    #MainMenu, footer {{
        visibility: hidden;
    }}
    [data-testid="stAppDeployButton"], [data-testid="stDeployButton"],
    [data-testid="stStatusWidget"] {{
        display: none !important;
    }}
    [data-testid="stHeader"] {{
        background: transparent !important;
    }}
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"] {{
        display: flex !important;
        visibility: visible !important;
        z-index: 999999 !important;
    }}
    .app-title {{
        font-size: 2.2rem;
        font-weight: 700;
        margin-bottom: 0.25rem;
        line-height: 1.2;
    }}
    .app-subtitle {{
        font-size: 1rem;
        color: {muted};
        margin-bottom: 1.5rem;
        line-height: 1.5;
    }}
    .welcome-card {{
        background: {card_bg};
        border: 1px solid {border};
        border-radius: 10px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.5rem;
    }}
    .welcome-title {{
        font-size: 1.1rem;
        font-weight: 600;
        margin-bottom: 0.35rem;
    }}
    .welcome-subtitle {{
        font-size: 0.95rem;
        color: {muted};
        line-height: 1.5;
    }}
    .academic-divider {{
        height: 1px;
        background: {border};
        margin: 1rem 0;
        border: none;
    }}
    .continuation-label {{
        font-size: 0.82rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: {muted};
        margin-top: 1rem;
        margin-bottom: 0.5rem;
    }}
    </style>
    """
