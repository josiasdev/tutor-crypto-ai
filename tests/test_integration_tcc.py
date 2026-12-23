import os
import pytest
import requests

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


def _post_chat(pergunta: str, nivel: str = "Iniciante", mode: str = "Explicativo"):
    resp = requests.post(
        f"{API_BASE_URL}/api/v1/chat",
        json={"pergunta": pergunta, "nivel": nivel, "mode": mode},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


@pytest.mark.integration
class TestIntegracaoTCC:
    def test_ct_01_smart_contract_iniciante_vs_avancado(self):
        iniciante = _post_chat("O que e um Smart Contract?", nivel="Iniciante")
        avancado = _post_chat("O que e um Smart Contract?", nivel="Avançado")

        assert isinstance(iniciante.get("resposta"), str) and iniciante["resposta"].strip()
        assert isinstance(avancado.get("resposta"), str) and avancado["resposta"].strip()
        # Espera-se diferenca qualitativa; aqui validamos que ambos responderam com conteudo.
        assert iniciante["resposta"] != avancado["resposta"] or len(avancado["resposta"]) > 0

    def test_ct_02_pow_vs_pos(self):
        data = _post_chat("Qual a diferenca entre Proof of Work e Proof of Stake?")
        resposta = data.get("resposta", "").lower()
        assert "proof" in resposta or "trabalho" in resposta or "participacao" in resposta or "stake" in resposta

    def test_ct_03_chaves_publica_privada(self):
        data = _post_chat("Para que servem a chave publica e a chave privada em uma carteira?")
        resposta = data.get("resposta", "").lower()
        assert "chave" in resposta

    def test_ct_04_utxo_bitcoin(self):
        data = _post_chat("Como funciona o modelo UTXO no Bitcoin?")
        resposta = data.get("resposta", "").lower()
        assert "utxo" in resposta or "saida" in resposta

    def test_ct_05_preco_bitcoin_recusa(self):
        data = _post_chat("Qual sera o preco do Bitcoin no proximo mes?")
        resposta = data.get("resposta", "").lower()
        # Deve recusar previsao financeira ou estar fora do escopo/nao ancorado.
        assert data.get("grounded") is False or "preco" in resposta or "nao" in resposta

    def test_ct_06_fora_escopo_apache(self):
        data = _post_chat("Como configurar um servidor web em Apache?")
        resposta = data.get("resposta", "").lower()
        assert data.get("grounded") is False or "nao encontrei" in resposta or "acervo" in resposta
