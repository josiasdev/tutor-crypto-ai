"""Estilos da interface com paleta centralizada por tema.

O tema nativo do Streamlit fica travado no modo escuro (ver
`.streamlit/config.toml`). O toggle "Modo escuro" da barra lateral alterna
entre `THEMES["dark"]` e `THEMES["light"]`, e as variaveis CSS emitidas por
`get_styles` aplicam a paleta escolhida em todos os componentes, mantendo
contraste legivel nas duas aparencias.
"""

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0B1220",
        "sidebar-bg": "#0A101C",
        "surface": "#111B2E",
        "surface-alt": "#172A46",
        "text": "#E6EDF7",
        "muted": "#9FB0C9",
        "border": "#1F2F4A",
        "border-strong": "#2A3D5C",
        "primary": "#2563EB",
        "primary-hover": "#1D4ED8",
        "primary-soft": "#172A46",
        "link": "#60A5FA",
        "on-primary": "#FFFFFF",
        "code-bg": "#0D1626",
        "user-bubble": "#16233C",
        "input-bg": "#111B2E",
        "placeholder": "#7C8DB0",
        "hover": "rgba(148, 163, 184, 0.14)",
        "card-hover": "#16233C",
        "border-subtle": "#2A3D5C",
        "icon-color": "#9FB0C9",
        "alert-bg": "#111B2E",
        "alert-border": "#2563EB",
        "alert-text": "#E6EDF7",
        "alert-icon": "#60A5FA",
        "error-bg": "#B91C1C",
        "error-border": "#F87171",
        "error-text": "#FFFFFF",
        "error-icon": "#FFFFFF",
        "success-bg": "#15803D",
        "success-border": "#4ADE80",
        "success-text": "#FFFFFF",
        "success-icon": "#FFFFFF",
        "warning-bg": "#B45309",
        "warning-border": "#FBBF24",
        "warning-text": "#FFFFFF",
        "warning-icon": "#FFFFFF",
    },
    "light": {
        "bg": "#F4F8FF",
        "sidebar-bg": "#EDF3FE",
        "surface": "#FFFFFF",
        "surface-alt": "#EAF1FB",
        "text": "#0F172A",
        "muted": "#475569",
        "border": "#D6E3F5",
        "border-strong": "#B9CDEB",
        "primary": "#2563EB",
        "primary-hover": "#1D4ED8",
        "primary-soft": "#DBEAFE",
        "link": "#1D4ED8",
        "on-primary": "#FFFFFF",
        "code-bg": "#F1F5FB",
        "user-bubble": "#DBEAFE",
        "input-bg": "#FFFFFF",
        "placeholder": "#64748B",
        "hover": "rgba(37, 99, 235, 0.10)",
        "card-hover": "#F0F6FF",
        "border-subtle": "#CBD5E1",
        "icon-color": "#0F172A",
        "alert-bg": "#EFF6FF",
        "alert-border": "#2563EB",
        "alert-text": "#1E3A8A",
        "alert-icon": "#1D4ED8",
        "error-bg": "#DC2626",
        "error-border": "#B91C1C",
        "error-text": "#FFFFFF",
        "error-icon": "#FFFFFF",
        "success-bg": "#16A34A",
        "success-border": "#15803D",
        "success-text": "#FFFFFF",
        "success-icon": "#FFFFFF",
        "warning-bg": "#D97706",
        "warning-border": "#B45309",
        "warning-text": "#FFFFFF",
        "warning-icon": "#FFFFFF",
    },
}


def get_styles(theme: str = "dark") -> str:
    """Retorna o CSS da interface para a paleta indicada (dark ou light)."""
    palette = THEMES.get(theme, THEMES["dark"])
    css_vars = "\n".join(
        f"    --ui-{name}: {value};" for name, value in palette.items()
    )

    return f"""
    <style>
    :root {{
{css_vars}
    }}

    /* --- Superficies globais --- */
    [data-testid="stAppViewContainer"] {{
        background: var(--ui-bg) !important;
        color: var(--ui-text) !important;
    }}
    [data-testid="stSidebar"] {{
        background: var(--ui-sidebar-bg) !important;
        color: var(--ui-text) !important;
    }}
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div {{
        background: var(--ui-bg) !important;
    }}
    [data-testid="stHeader"] {{
        background: transparent !important;
    }}

    /* --- Texto, rotulos e links --- */
    [data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {{
        color: var(--ui-text) !important;
    }}
    [data-testid="stCaptionContainer"] {{
        color: var(--ui-muted) !important;
    }}
    [data-testid="stAppViewContainer"] :is(h1, h2, h3, h4, h5, h6):not([data-testid^="stAlert"]),
    [data-testid="stSidebar"] :is(h1, h2, h3, h4, h5, h6) {{
        color: var(--ui-text) !important;
    }}
    [data-testid="stWidgetLabel"] {{
        color: var(--ui-text) !important;
    }}
    [data-testid="stAppViewContainer"] label,
    [data-testid="stSidebar"] label {{
        color: var(--ui-text) !important;
    }}
    [data-testid="stAppViewContainer"] a,
    [data-testid="stSidebar"] a {{
        color: var(--ui-link) !important;
    }}

    /* --- Espacamento superior reduzido da area principal --- */
    [data-testid="stMainBlockContainer"] {{
        padding-top: 1rem !important;
    }}

    /* --- Legenda de rodape abaixo da barra de entrada do chat --- */
    [data-testid="stBottom"]::after {{
        content: "Respostas baseadas no acervo curado em português. Não substitui recomendação financeira.";
        display: block;
        text-align: center;
        font-size: 0.8rem;
        line-height: 1.4;
        color: var(--ui-muted);
        padding: 0.45rem 1rem 0.1rem;
    }}

    /* --- Layout da coluna central (760px a 820px) --- */
    .block-container {{
        max-width: 800px !important;
    }}

    /* --- Expander (Trilha de Aprendizagem e Fontes consultadas) --- */
    [data-testid="stExpander"] details {{
        border: 1px solid var(--ui-border);
        border-radius: 12px;
        background: var(--ui-surface);
        box-shadow: none;
    }}
    [data-testid="stExpander"] summary {{
        background: var(--ui-surface);
        color: var(--ui-text);
        padding: 0.85rem 1rem;
        border-radius: 12px;
    }}
    [data-testid="stExpander"] summary:hover {{
        background: var(--ui-card-hover);
    }}
    [data-testid="stExpander"] summary > div[data-testid="stMarkdownContainer"] {{
        color: var(--ui-text) !important;
        font-weight: 600;
    }}
    [data-testid="stExpander"] summary :is(svg, [data-testid="stIconMaterial"]) {{
        color: var(--ui-icon-color);
        fill: currentColor;
    }}
    [data-testid="stExpander"] summary svg[data-testid="stExpanderToggleIcon"] {{
        color: var(--ui-icon-color) !important;
        fill: var(--ui-icon-color) !important;
    }}
    [data-testid="stExpanderDetails"] {{
        background: var(--ui-surface);
        border-top: 1px solid var(--ui-border);
        border-radius: 0 0 12px 12px;
        padding: 0.75rem 1rem 1rem;
    }}

    /* --- Barra e campo de entrada do chat --- */
    [data-testid="stChatInput"],
    [data-testid="stChatInput"] > div {{
        background: var(--ui-input-bg) !important;
        border-color: var(--ui-border-strong) !important;
    }}
    [data-testid="stChatInput"] {{
        border: 1px solid var(--ui-border-strong);
        border-radius: 16px;
        box-shadow: none;
    }}
    [data-testid="stChatInput"]:focus-within {{
        border-color: var(--ui-primary);
        box-shadow: 0 0 0 3px var(--ui-primary-soft);
    }}
    [data-testid="stChatInput"] textarea,
    [data-testid="stChatInputTextArea"] {{
        background: transparent !important;
        color: var(--ui-text) !important;
    }}
    [data-testid="stChatInput"] textarea::placeholder,
    [data-testid="stChatInputTextArea"]::placeholder {{
        color: var(--ui-placeholder) !important;
    }}
    /* Seta de envio: o testid fica no proprio <button>, por isso os
       seletores cobrem o elemento e um possivel wrapper. */
    [data-testid="stChatInputSubmitButton"]:not(:disabled),
    [data-testid="stChatInputSubmitButton"] button:not(:disabled) {{
        background: transparent !important;
        color: var(--ui-primary) !important;
    }}
    [data-testid="stChatInputSubmitButton"]:not(:disabled):hover,
    [data-testid="stChatInputSubmitButton"] button:not(:disabled):hover {{
        background: var(--ui-hover) !important;
    }}
    [data-testid="stChatInputSubmitButton"]:not(:disabled) :is(svg, [data-testid^="stIcon"]),
    [data-testid="stChatInputSubmitButton"] button:not(:disabled) :is(svg, [data-testid^="stIcon"]) {{
        color: var(--ui-primary) !important;
        fill: var(--ui-primary) !important;
    }}
    [data-testid="stChatInputSubmitButton"]:not(:disabled):hover :is(svg, [data-testid^="stIcon"]),
    [data-testid="stChatInputSubmitButton"] button:not(:disabled):hover :is(svg, [data-testid^="stIcon"]) {{
        color: var(--ui-primary-hover) !important;
        fill: var(--ui-primary-hover) !important;
    }}
    /* Estado desabilitado (campo vazio): sem texto no icone, o Streamlit
       usa a cor clara do tema escuro, invisivel no fundo claro. */
    [data-testid="stChatInputSubmitButton"]:disabled,
    [data-testid="stChatInputSubmitButton"] button:disabled {{
        background: var(--ui-surface-alt) !important;
    }}
    [data-testid="stChatInputSubmitButton"]:disabled :is(svg, [data-testid^="stIcon"]),
    [data-testid="stChatInputSubmitButton"] button:disabled :is(svg, [data-testid^="stIcon"]) {{
        color: var(--ui-muted) !important;
        fill: var(--ui-muted) !important;
    }}

    /* --- Botoes --- */
    [data-testid="stButton"] button[kind="secondary"] {{
        background: var(--ui-surface);
        color: var(--ui-text);
        border: 1px solid var(--ui-border);
        transition: background 0.15s ease, border-color 0.15s ease;
    }}
    [data-testid="stButton"] button[kind="secondary"]:hover:not(:disabled) {{
        background: var(--ui-card-hover);
        border-color: var(--ui-primary);
        color: var(--ui-text);
    }}
    [data-testid="stButton"] button[kind="primary"] {{
        background: var(--ui-primary);
        border-color: var(--ui-primary);
        color: var(--ui-on-primary);
    }}
    [data-testid="stButton"] button[kind="primary"]:hover:not(:disabled) {{
        background: var(--ui-primary-hover);
        border-color: var(--ui-primary-hover);
        color: var(--ui-on-primary);
    }}
    /* Texto branco dentro dos botoes primarios: o Streamlit envolve o rotulo
       em p/span/div, que herdam cor propria do tema claro. */
    [data-testid="stButton"] button[kind="primary"] :is(p, span, div),
    [class*="st-key-"] button[kind="primary"] :is(p, span, div) {{
        color: var(--ui-on-primary) !important;
    }}
    [data-testid="stButton"] button[kind="primary"]:hover:not(:disabled) :is(p, span, div),
    [class*="st-key-"] button[kind="primary"]:hover:not(:disabled) :is(p, span, div) {{
        color: var(--ui-on-primary) !important;
    }}
    [data-testid="stButton"] button[kind="tertiary"]:hover:not(:disabled) {{
        background: var(--ui-hover) !important;
    }}

    /* --- Radio, toggle e segmented control --- */
    [data-testid="stRadioOption"] > div > div:first-child {{
        border-color: var(--ui-border-strong) !important;
        background: var(--ui-input-bg) !important;
    }}
    [data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {{
        background: var(--ui-primary) !important;
        border-color: var(--ui-primary) !important;
    }}
    [data-testid="stCheckbox"] label > div:first-of-type {{
        background: var(--ui-border-strong) !important;
        border-color: var(--ui-border-strong) !important;
    }}
    [data-testid="stCheckbox"][data-selected="true"] label > div:first-of-type {{
        background: var(--ui-primary) !important;
        border-color: var(--ui-primary) !important;
    }}
    [data-testid="stCheckbox"] label > div:first-of-type > div {{
        background: var(--ui-on-primary) !important;
    }}
    button[data-variant="segmented_control"] {{
        background: var(--ui-surface) !important;
        color: var(--ui-text) !important;
        border-color: var(--ui-border-subtle) !important;
    }}
    button[data-variant="segmented_control"] :is(p, span, div) {{
        color: var(--ui-text) !important;
    }}
    button[data-variant="segmented_control"]:hover:not(:disabled) {{
        background: var(--ui-card-hover) !important;
        color: var(--ui-text) !important;
    }}
    button[data-variant="segmented_control"]:hover:not(:disabled) :is(p, span, div) {{
        color: var(--ui-text) !important;
    }}
    button[data-variant="segmented_control"][data-selected="true"] {{
        background: var(--ui-primary) !important;
        color: var(--ui-on-primary) !important;
        border-color: var(--ui-primary) !important;
    }}
    button[data-variant="segmented_control"][data-selected="true"] :is(p, span, div) {{
        color: var(--ui-on-primary) !important;
    }}
    button[data-variant="segmented_control"][data-selected="true"]:hover:not(:disabled) {{
        background: var(--ui-primary-hover) !important;
        color: var(--ui-on-primary) !important;
    }}
    button[data-variant="segmented_control"][data-selected="true"]:hover:not(:disabled) :is(p, span, div) {{
        color: var(--ui-on-primary) !important;
    }}
    /* Seletor de nivel: no app o seletor horizontal e um segmented control
       (regra acima, texto branco no azul). Os radios verticais da barra
       lateral mantem texto escuro: so o circulo fica azul. */
    [data-testid="stRadioOption"] > div > div:first-child {{
        border-color: var(--ui-border-subtle) !important;
    }}
    [data-testid="stRadioOption"] :is(p, span, div) {{
        color: var(--ui-text) !important;
    }}

    /* --- Mensagens do chat --- */
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
        background: var(--ui-user-bubble);
        border: 1px solid var(--ui-border);
        border-radius: 12px;
    }}

    /* --- Codigo e tabelas em Markdown --- */
    [data-testid="stMarkdownPre"] pre {{
        background: var(--ui-code-bg) !important;
        border: 1px solid var(--ui-border);
    }}
    [data-testid="stMarkdownPre"] code {{
        color: var(--ui-text) !important;
    }}
    [data-testid="stMarkdownContainer"] :not([data-testid="stMarkdownPre"]) > code {{
        background: var(--ui-surface-alt);
        color: var(--ui-text);
        border: 1px solid var(--ui-border);
    }}
    [data-testid="stMarkdownContainer"] table,
    [data-testid="stMarkdownContainer"] th,
    [data-testid="stMarkdownContainer"] td {{
        border-color: var(--ui-border) !important;
        color: var(--ui-text) !important;
    }}
    [data-testid="stMarkdownContainer"] thead tr,
    [data-testid="stMarkdownContainer"] th {{
        background: var(--ui-surface-alt) !important;
    }}

    /* --- Dicas de ajuda e popovers --- */
    [data-testid="stTooltipContent"],
    [data-testid="stPopoverBody"] {{
        background: var(--ui-surface) !important;
        color: var(--ui-text) !important;
        border: 1px solid var(--ui-border);
    }}

    /* Menu da conversa (popover da sidebar): gatilho, renomear e exportar
       no mesmo azul da conversa ativa, com texto branco. */
    [data-testid="stPopover"] button {{
        background: var(--ui-surface) !important;
        color: var(--ui-text) !important;
        border: 1px solid var(--ui-border) !important;
    }}
    [data-testid="stPopover"] button :is(span, svg, p, div) {{
        color: var(--ui-text) !important;
        fill: currentColor !important;
    }}
    [data-testid="stPopover"] button:hover {{
        background: var(--ui-card-hover) !important;
        border-color: var(--ui-primary) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stHorizontalBlock"]:has([data-testid="stButton"] button[kind="primary"]) [data-testid="stPopover"] button {{
        background: var(--ui-primary) !important;
        color: var(--ui-on-primary) !important;
        border: 1px solid var(--ui-primary) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stHorizontalBlock"]:has([data-testid="stButton"] button[kind="primary"]) [data-testid="stPopover"] button :is(span, svg, p, div) {{
        color: var(--ui-on-primary) !important;
        fill: currentColor !important;
    }}
    [data-testid="stSidebar"] [data-testid="stHorizontalBlock"]:has([data-testid="stButton"] button[kind="primary"]) [data-testid="stPopover"] button:hover {{
        background: var(--ui-primary-hover) !important;
        border-color: var(--ui-primary-hover) !important;
        color: var(--ui-on-primary) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stHorizontalBlock"]:has([data-testid="stButton"] button[kind="primary"]) [data-testid="stPopover"] button:focus-visible {{
        outline: 2px solid var(--ui-link) !important;
        outline-offset: 2px;
    }}

    /* Campo de renomear dentro do popover: fundo azul, texto/cursor brancos. */
    [data-testid="stPopoverBody"] [data-testid="stTextInputRootElement"],
    [data-testid="stPopoverBody"] [data-testid="stTextInput"] div[data-baseweb="input"],
    [data-testid="stPopoverBody"] [data-testid="stTextInput"] div[data-baseweb="base-input"] {{
        background: var(--ui-primary) !important;
        border-color: var(--ui-primary-hover) !important;
    }}
    [data-testid="stPopoverBody"] [data-testid="stTextInput"] input {{
        background: transparent !important;
        color: var(--ui-on-primary) !important;
        -webkit-text-fill-color: var(--ui-on-primary) !important;
        caret-color: var(--ui-on-primary) !important;
    }}
    [data-testid="stPopoverBody"] [data-testid="stTextInput"] input::placeholder {{
        color: rgba(255, 255, 255, 0.82) !important;
        -webkit-text-fill-color: rgba(255, 255, 255, 0.82) !important;
        opacity: 1 !important;
    }}

    /* Botao "Exportar Markdown" no popover: azul com texto branco legivel. */
    [data-testid="stPopoverBody"] [data-testid="stDownloadButton"] button {{
        background: var(--ui-primary) !important;
        color: var(--ui-on-primary) !important;
        border: 1px solid var(--ui-primary) !important;
    }}
    [data-testid="stPopoverBody"] [data-testid="stDownloadButton"] button :is(p, span, div, svg) {{
        color: var(--ui-on-primary) !important;
        fill: currentColor !important;
    }}
    [data-testid="stPopoverBody"] [data-testid="stDownloadButton"] button:hover:not(:disabled) {{
        background: var(--ui-primary-hover) !important;
        border-color: var(--ui-primary-hover) !important;
        color: var(--ui-on-primary) !important;
    }}
    [data-testid="stPopoverBody"] [data-testid="stDownloadButton"] button:focus-visible {{
        outline: 2px solid var(--ui-link) !important;
        outline-offset: 2px;
    }}

    /* --- Alertas (st.info, st.warning, st.error, st.success) --- */
    [data-testid="stAlert"] {{
        background: var(--ui-alert-bg) !important;
        border: 1px solid var(--ui-alert-border) !important;
        border-left: 4px solid var(--ui-alert-border) !important;
        color: var(--ui-alert-text) !important;
    }}
    [data-testid="stAlert"] :is(p, span, div, a, li):not([data-testid="stAlertDynamicIcon"]) {{
        color: var(--ui-alert-text) !important;
    }}
    [data-testid="stAlert"] :is(svg, [data-testid^="stIcon"]),
    [data-testid="stAlertDynamicIcon"] {{
        color: var(--ui-alert-icon) !important;
        fill: currentColor;
    }}
    /* Erro: vermelho com texto branco, visivel no claro e no escuro. */
    [data-testid="stAlert"]:has([data-testid="stAlertContentError"]),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="negative"]) {{
        background: var(--ui-error-bg) !important;
        border-color: var(--ui-error-border) !important;
        color: var(--ui-error-text) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) :is(p, span, div, a, li, code),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="negative"]) :is(p, span, div, a, li, code) {{
        color: var(--ui-error-text) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) :is(svg, [data-testid^="stIcon"], [data-testid="stAlertDynamicIcon"]),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="negative"]) :is(svg, [data-testid^="stIcon"], [data-testid="stAlertDynamicIcon"]) {{
        color: var(--ui-error-icon) !important;
        fill: currentColor !important;
    }}
    /* Sucesso: verde com texto branco. */
    [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="positive"]) {{
        background: var(--ui-success-bg) !important;
        border-color: var(--ui-success-border) !important;
        color: var(--ui-success-text) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) :is(p, span, div, a, li, code),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="positive"]) :is(p, span, div, a, li, code) {{
        color: var(--ui-success-text) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) :is(svg, [data-testid^="stIcon"], [data-testid="stAlertDynamicIcon"]),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="positive"]) :is(svg, [data-testid^="stIcon"], [data-testid="stAlertDynamicIcon"]) {{
        color: var(--ui-success-icon) !important;
        fill: currentColor !important;
    }}
    /* Aviso: contraste alto nos dois temas. */
    [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="warning"]) {{
        background: var(--ui-warning-bg) !important;
        border-color: var(--ui-warning-border) !important;
        color: var(--ui-warning-text) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) :is(p, span, div, a, li, code),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="warning"]) :is(p, span, div, a, li, code) {{
        color: var(--ui-warning-text) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) :is(svg, [data-testid^="stIcon"], [data-testid="stAlertDynamicIcon"]),
    [data-testid="stAlert"]:has([data-baseweb="notification"][kind="warning"]) :is(svg, [data-testid^="stIcon"], [data-testid="stAlertDynamicIcon"]) {{
        color: var(--ui-warning-icon) !important;
        fill: currentColor !important;
    }}

    /* --- Avaliacao rapida (feedback) --- */
    [data-testid="stFeedbackButton"]:hover {{
        background: var(--ui-hover) !important;
    }}

    /* --- Cabecalho da aplicacao --- */
    .header-centered {{
        text-align: center;
        margin-bottom: 1.25rem;
    }}
    .app-title {{
        font-size: 2rem;
        font-weight: 700;
        margin-bottom: 0.35rem;
        line-height: 1.25;
        color: var(--ui-text);
    }}
    .app-subtitle {{
        font-size: 1.02rem;
        color: var(--ui-muted);
        line-height: 1.5;
    }}
    .app-bar {{
        font-size: 0.95rem;
        font-weight: 600;
        color: var(--ui-muted);
        padding-bottom: 0.6rem;
        margin-bottom: 0.9rem;
        border-bottom: 1px solid var(--ui-border);
    }}

    /* --- Badge de ancoragem --- */
    .anchor-badge {{
        display: inline-block;
        padding: 0.18rem 0.65rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        margin-bottom: 0.4rem;
    }}
    .badge-anchored {{
        background: var(--ui-primary-soft);
        color: var(--ui-link);
    }}
    .badge-out {{
        background: var(--ui-surface-alt);
        color: var(--ui-muted);
    }}

    /* --- Elementos auxiliares --- */
    .academic-divider {{
        height: 1px;
        background: var(--ui-border);
        margin: 1rem 0;
        border: none;
    }}
    .continuation-label {{
        font-size: 0.82rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--ui-muted);
        margin-top: 1rem;
        margin-bottom: 0.5rem;
    }}

    /* --- Cards de sugestao de perguntas --- */
    [class*="st-key-sug"] button {{
        text-align: left;
        min-height: 88px;
        height: auto;
        padding: 0.9rem 1rem;
        border-radius: 12px;
        background: var(--ui-surface);
        border: 1px solid var(--ui-border);
        color: var(--ui-text);
        font-weight: 500;
        line-height: 1.45;
        transition: background 0.15s ease, border-color 0.15s ease;
    }}
    [class*="st-key-sug"] button:hover:not(:disabled) {{
        background: var(--ui-card-hover);
        border-color: var(--ui-primary);
        color: var(--ui-text);
    }}

    /* --- Oculta controles padrao sem esconder a sidebar --- */
    #MainMenu, footer {{
        visibility: hidden;
    }}
    [data-testid="stAppDeployButton"], [data-testid="stDeployButton"],
    [data-testid="stStatusWidget"] {{
        display: none !important;
    }}
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"] {{
        display: flex !important;
        visibility: visible !important;
        z-index: 999999 !important;
    }}
    /* --- Setas de recolher/expandir: visiveis no fundo claro da sidebar --- */
    [data-testid="stSidebarCollapseButton"] svg,
    [data-testid="stExpandSidebarButton"] svg,
    [data-testid="collapsedControl"] svg,
    [data-testid="stSidebarCollapsedControl"] svg {{
        color: var(--ui-icon-color) !important;
        fill: var(--ui-icon-color) !important;
    }}
    [data-testid="stSidebarCollapseButton"] :is(p, span),
    [data-testid="stExpandSidebarButton"] :is(p, span) {{
        color: var(--ui-icon-color) !important;
    }}
    </style>
    """
