def get_styles(theme: str = "dark") -> str:
    """Retorna estilos CSS para o tema claro/escuro com tom azul."""
    if theme == "light":
        palette = {
            "bg": "#F4F8FF",
            "bg2": "#FFFFFF",
            "sidebar": "#EAF1FB",
            "text": "#0F172A",
            "muted": "#475569",
            "border": "#D6E3F5",
            "accent": "#2563EB",
            "accent_soft": "#DBEAFE",
            "bubble_user": "#EFF6FF",
            "bubble_assistant": "#FFFFFF",
            "input_bg": "#FFFFFF",
        }
    else:
        palette = {
            "bg": "#0B1220",
            "bg2": "#111B2E",
            "sidebar": "#0A1020",
            "text": "#E6EDF7",
            "muted": "#9FB0C9",
            "border": "#1F2F4A",
            "accent": "#3B82F6",
            "accent_soft": "#172A46",
            "bubble_user": "#13233D",
            "bubble_assistant": "#111B2E",
            "input_bg": "#111B2E",
        }

    p = palette
    return f"""
    <style>
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"],
    [data-testid="stBottom"],
    [data-testid="stBottomBlockContainer"],
    [data-testid="stHeader"] {{
        background-color: {p["bg"]};
        color: {p["text"]};
    }}
    [data-testid="stSidebar"] {{
        background-color: {p["sidebar"]};
        border-right: 1px solid {p["border"]};
    }}
    [data-testid="stSidebar"] * {{
        color: {p["text"]};
    }}
    .block-container {{
        padding-top: 2rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 860px !important;
    }}
    /* Remove topbar vazia, mas mantém controles da sidebar */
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
    [data-testid="stToolbar"] {{
        right: 1rem;
    }}
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"] {{
        display: flex !important;
        visibility: visible !important;
        z-index: 999999 !important;
    }}
    html, body, [class*="css"] {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        color: {p["text"]};
        background-color: {p["bg"]};
    }}
    [data-testid="stBottom"] > div {{
        background-color: {p["bg"]} !important;
    }}
    .app-title {{
        font-size: 2.2rem;
        font-weight: 700;
        color: {p["text"]};
        margin-bottom: 0.25rem;
        line-height: 1.2;
    }}
    .app-subtitle {{
        font-size: 1rem;
        color: {p["muted"]};
        margin-bottom: 1.5rem;
        line-height: 1.5;
    }}
    .academic-divider {{
        height: 1px;
        background: {p["border"]};
        margin: 1rem 0;
        border: none;
    }}
    .continuation-label {{
        font-size: 0.82rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: {p["muted"]};
        margin-top: 1rem;
        margin-bottom: 0.5rem;
    }}
    div[data-testid="stChatMessage"] {{
        background: {p["bubble_assistant"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 1rem;
        margin-bottom: 0.8rem;
    }}
    div[data-testid="stChatInput"] textarea {{
        background-color: {p["input_bg"]} !important;
        color: {p["text"]} !important;
        border-color: {p["border"]} !important;
    }}
    div[data-testid="stChatInput"] {{
        border-color: {p["border"]} !important;
    }}
    .stButton > button {{
        border: 1px solid {p["border"]};
        color: {p["text"]};
        background: {p["bg2"]};
    }}
    .stButton > button:hover {{
        border-color: {p["accent"]};
        color: {p["accent"]};
    }}
    /* Acento azul nos controles de radio/seleção */
    div[role="radiogroup"] label[data-checked="true"] span {{
        color: {p["accent"]} !important;
    }}
    </style>
    """
