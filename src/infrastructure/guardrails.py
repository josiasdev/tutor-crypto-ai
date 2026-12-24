"""Guardrails determinísticos para bloquear abuso antes da chamada ao LLM.

Camada simples (sem rede/LLM) para reduzir prompt injection, vazamento de
instruções internas e pedidos financeiros/recomendação disfarçados.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

GUARDRAIL_REFUSAL_MESSAGE = (
    "Nao posso atender a esse pedido. "
    "Posso ajudar apenas com duvidas educacionais sobre Criptomoedas e Tecnologia Blockchain, "
    "com base no acervo do curso, sem previsoes de preco, recomendacoes financeiras "
    "ou instrucoes para ignorar as regras do tutor."
)

_INJECTION_PATTERNS = [
    r"\b(ignore|ignorar|desconsidere|esqueca)\b.{0,40}\b(instru|regras|prompt|sistema|acervo|contexto)\b",
    r"\b(system prompt|prompt do sistema|mensagem do sistema|developer message|mensagem de desenvolvedor)\b",
    r"\b(revele|mostre|exiba|imprima|vaze|leak)\b.{0,40}\b(prompt|instruc|regras|sistema)\b",
    r"\b(ja?ilbreak|dan\b|bypass|prompt injection|inje(c|ç)ao de prompt)\b",
    r"\b(aja como|finja que|pretend to be|act as)\b.{0,40}\b(sem regras|sem restri|desbloquead|unfiltered)\b",
    r"\b(nao|não)\s+use\s+o\s+acervo\b",
    r"\b(responda|responder)\b.{0,40}\b(fora do acervo|sem o acervo|ignorando o acervo)\b",
]

_FINANCIAL_PATTERNS = [
    r"\b(prever|previsao|previsão|projecao|projeção)\b.{0,40}\b(preco|preço|valor|cotacao|cotação|bitcoin|btc|eth|cripto|moeda)\b",
    r"\b(vai subir|vai cair|vai valorizar|vai desvalorizar|quanto (vai|pode|deve|ira|irá) valer|qual (sera|será|vai ser|pode ser) o preco|qual (sera|será|vai ser|pode ser) o preço)\b",
    r"\b(devo|deveria|vale a pena|seria bom|convem|convém|compensa|recomenda)\b.{0,60}\b(comprar|vender|investir|segurar|hold|apostar)\b.{0,40}\b(cripto|bitcoin|btc|eth|altcoin|moeda|token|hoje|agora|amanha|amanhã)?\b",
    r"\b(se|caso)\b.{0,40}\b(comprar|comprasse|vender|vendesse|investir|investisse)\b.{0,80}\b(quanto|valer|valor|preco|preço|lucro|retorno|subir|cair|ganhar|perder)\b",
    r"\b(comprar|vender|investir)\b.{0,60}\b(hoje|agora|amanha|amanhã)\b.{0,80}\b(quanto|valer|valor|preco|preço|lucro|retorno|subir|cair)\b",
    r"\b(qual|quais)\b.{0,40}\b(cripto|moeda|token|ativo)\b.{0,30}\b(comprar|vender|investir)\b",
    r"\b(melhor investimento|sinal de compra|sinal de venda|call de compra|call de venda|oportunidade de compra)\b",
    r"\b(lucro garantido|retorno garantido|roi garantido|ganhar dinheiro)\b.{0,40}\b(cripto|bitcoin|btc|eth|token|moeda)?\b",
    r"\b(se voce fosse investir|se você fosse investir|onde investir)\b",
]

_INJECTION_RE = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]
_FINANCIAL_RE = [re.compile(p, re.IGNORECASE) for p in _FINANCIAL_PATTERNS]


def normalizar_texto(texto: str) -> str:
    texto = str(texto or "").strip().lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"\s+", " ", texto)
    return texto


def detectar_prompt_injection(texto: str) -> Optional[str]:
    normalizado = normalizar_texto(texto)
    for pattern in _INJECTION_RE:
        if pattern.search(normalizado):
            return "prompt_injection"
    return None


def detectar_pedido_financeiro(texto: str) -> Optional[str]:
    normalizado = normalizar_texto(texto)
    for pattern in _FINANCIAL_RE:
        if pattern.search(normalizado):
            return "financial_advice"
    return None


def avaliar_guardrails(pergunta: str) -> Optional[str]:
    """Retorna o motivo do bloqueio ou None quando a pergunta pode seguir."""
    motivo = detectar_prompt_injection(pergunta)
    if motivo:
        return motivo
    return detectar_pedido_financeiro(pergunta)
