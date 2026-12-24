"""Testes de contraste do CSS da interface (modo claro e modo escuro)."""

import re

from src.presentation.styles import THEMES, get_styles

CHAVES_NOVAS = (
    "border-subtle",
    "icon-color",
    "alert-bg",
    "alert-border",
    "alert-text",
    "alert-icon",
)

CHAVES_ALERTA_TIPO = (
    "error-bg",
    "error-border",
    "error-text",
    "error-icon",
    "success-bg",
    "success-border",
    "success-text",
    "success-icon",
    "warning-bg",
    "warning-border",
    "warning-text",
    "warning-icon",
)

SELETORES_OBRIGATORIOS = (
    # Bug 1: seletor horizontal de nivel (segmented control) ativo com texto branco.
    'button[data-variant="segmented_control"][data-selected="true"] :is(p, span, div)',
    'button[data-variant="segmented_control"][data-selected="true"]:hover:not(:disabled) :is(p, span, div)',
    # Bug 2: botoes primarios com texto branco nos descendentes.
    '[data-testid="stButton"] button[kind="primary"] :is(p, span, div)',
    # Bug 3: setas de recolher/expandir em cor escura.
    '[data-testid="stSidebarCollapseButton"] svg',
    '[data-testid="stExpander"] summary svg[data-testid="stExpanderToggleIcon"]',
    # Bug 4: alerta (st.info) legivel no modo claro.
    '[data-testid="stAlert"]',
    # Bug 5: seta de envio do chat_input (habilitado e desabilitado).
    '[data-testid="stChatInputSubmitButton"]:not(:disabled) :is(svg, [data-testid^="stIcon"])',
    '[data-testid="stChatInputSubmitButton"]:disabled :is(svg, [data-testid^="stIcon"])',
)

SELETORES_ALERTA_TIPO = (
    '[data-testid="stAlert"]:has([data-testid="stAlertContentError"])',
    '[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"])',
    '[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"])',
)


class TestPaleta:
    def test_tema_claro_possui_as_chaves_novas(self):
        for chave in CHAVES_NOVAS:
            assert chave in THEMES["light"], f"chave ausente no tema claro: {chave}"
            assert THEMES["light"][chave].startswith("#")

    def test_tema_escuro_possui_as_chaves_novas(self):
        # Sem estas chaves o CSS lancaria variavel indefinida no modo escuro.
        for chave in CHAVES_NOVAS:
            assert chave in THEMES["dark"], f"chave ausente no tema escuro: {chave}"

    def test_temas_possuem_chaves_de_alerta_por_tipo(self):
        for tema in ("light", "dark"):
            for chave in CHAVES_ALERTA_TIPO:
                assert chave in THEMES[tema], f"chave ausente no tema {tema}: {chave}"
                assert THEMES[tema][chave].startswith("#")

    def test_valores_do_modo_claro(self):
        claro = THEMES["light"]
        assert claro["icon-color"] == "#0F172A"
        assert claro["alert-bg"] == "#EFF6FF"
        assert claro["alert-border"] == "#2563EB"
        assert claro["alert-text"] == "#1E3A8A"
        assert claro["alert-icon"] == "#1D4ED8"
        assert claro["border-subtle"] == "#CBD5E1"

    def test_mantem_contraste_wcag_no_alerta_claro(self):
        # Texto #1E3A8A sobre fundo #EFF6FF: contraste > 7:1 (niveis AA e AAA).
        claro = THEMES["light"]

        def luminancia(hex_color: str) -> float:
            canais = [
                int(hex_color[pos : pos + 2], 16) / 255
                for pos in (1, 3, 5)
            ]
            linear = [
                c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                for c in canais
            ]
            return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

        claro_lum = luminancia(claro["alert-bg"])
        texto_lum = luminancia(claro["alert-text"])
        contraste = (max(claro_lum, texto_lum) + 0.05) / (min(claro_lum, texto_lum) + 0.05)
        assert contraste >= 4.5

    def test_erro_usa_vermelho_com_texto_branco(self):
        for tema in ("light", "dark"):
            paleta = THEMES[tema]
            assert paleta["error-text"] == "#FFFFFF"
            assert paleta["error-icon"] == "#FFFFFF"
            assert paleta["error-bg"].startswith("#")

            def luminancia(hex_color: str) -> float:
                canais = [int(hex_color[pos : pos + 2], 16) / 255 for pos in (1, 3, 5)]
                linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
                return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

            contraste = (1.0 + 0.05) / (luminancia(paleta["error-bg"]) + 0.05)
            assert contraste >= 4.5, f"contraste insuficiente no erro ({tema}): {contraste}"

    def test_texto_branco_sobre_azul_primario(self):
        # on-primary branco sobre primary #2563EB: contraste > 4.5:1 (AA).
        def luminancia(hex_color: str) -> float:
            canais = [
                int(hex_color[pos : pos + 2], 16) / 255
                for pos in (1, 3, 5)
            ]
            linear = [
                c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                for c in canais
            ]
            return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

        primario = luminancia(THEMES["light"]["primary"])
        branco = 1.0
        contraste = (branco + 0.05) / (primario + 0.05)
        assert contraste >= 4.5


class TestCssGerado:
    def test_variaveis_novas_emitidas_nos_dois_temas(self):
        for tema in ("light", "dark"):
            css = get_styles(tema)
            for chave in CHAVES_NOVAS:
                assert f"--ui-{chave}:" in css, f"{chave} ausente no CSS do tema {tema}"

    def test_seletores_de_contraste_presentes(self):
        css = get_styles("light")
        for seletor in SELETORES_OBRIGATORIOS:
            assert seletor in css, f"seletor ausente: {seletor}"
        for seletor in SELETORES_ALERTA_TIPO:
            assert seletor in css, f"seletor ausente: {seletor}"

    def test_cores_forcadas_com_important(self):
        css = get_styles("light")
        # Regras de contraste precisam vencer os estilos nativos do Streamlit.
        blocos = re.findall(r"[^{}]+\{[^}]*\}", css)
        for seletor in (*SELETORES_OBRIGATORIOS, *SELETORES_ALERTA_TIPO):
            bloco = next((b for b in blocos if seletor in b), None)
            assert bloco is not None, f"bloco nao encontrado: {seletor}"
            assert "!important" in bloco, f"sem !important: {seletor}"

    def test_alerta_usa_variaveis_do_tema(self):
        css = get_styles("light")
        assert "var(--ui-alert-bg)" in css
        assert "var(--ui-alert-text)" in css
        assert "var(--ui-alert-icon)" in css
        assert "var(--ui-error-bg)" in css
        assert "var(--ui-error-text)" in css
        assert "var(--ui-success-bg)" in css
        assert "var(--ui-warning-bg)" in css

    def test_setas_usam_variavel_de_icone(self):
        css = get_styles("light")
        assert "var(--ui-icon-color)" in css

    def test_radio_vertical_nao_forca_texto_branco(self):
        """Regressao: no modo claro o radio da barra lateral tem fundo
        transparente; forcar texto branco deixaria o rotulo ilegivel."""
        css = get_styles("light")
        assert '[data-testid="stRadioOption"][data-selected="true"] :is(p, span, div)' not in css
        assert '[data-testid="stRadioOption"] :is(p, span, div)' in css

    def test_textos_sem_web3_emoji_ou_travessao(self):
        for tema in ("light", "dark"):
            css = get_styles(tema)
            assert "Web3" not in css
            assert "—" not in css
            assert not re.search(r"[\U0001F300-\U0001FAFF]", css)
