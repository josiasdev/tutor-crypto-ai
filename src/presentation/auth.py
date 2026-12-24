import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional

from fastapi import Header, HTTPException


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _get_secret() -> str:
    return os.getenv("JWT_SECRET_KEY", "change-me-in-local-dev")


def create_session_token(session_id: str, expires_in_seconds: int = 60 * 60 * 24) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": session_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + expires_in_seconds,
    }
    header_part = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_part = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_part}.{payload_part}".encode("utf-8")
    signature = hmac.new(_get_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_part}.{payload_part}.{_b64url_encode(signature)}"


def verify_session_token(token: str) -> dict:
    try:
        header_part, payload_part, signature_part = token.split(".")
        signing_input = f"{header_part}.{payload_part}".encode("utf-8")
        expected = hmac.new(_get_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual = _b64url_decode(signature_part)
        if not hmac.compare_digest(expected, actual):
            raise ValueError("Assinatura invalida")
        payload = json.loads(_b64url_decode(payload_part))
        exp = int(payload.get("exp", 0))
        if exp < int(time.time()):
            raise ValueError("Token expirado")
        return payload
    except Exception as exc:
        raise ValueError(f"Token invalido: {exc}") from exc


def get_optional_session_token(authorization: Optional[str] = Header(default=None)) -> Optional[dict]:
    """
    Controle leve de sessao JWT.
    - Sem Authorization: permite uso local (compatibilidade).
    - Com Authorization Bearer: valida e rejeita se invalido.
    """
    if not authorization:
        return None
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Cabecalho Authorization invalido.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        return verify_session_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def require_admin_token(x_admin_token: Optional[str] = Header(default=None)) -> str:
    """Protege endpoints administrativos por token de ambiente (ADMIN_TOKEN)."""
    expected = os.getenv("ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="ADMIN_TOKEN nao configurado no servidor.")
    if not x_admin_token or not hmac.compare_digest(str(x_admin_token), str(expected)):
        raise HTTPException(status_code=401, detail="Token administrativo invalido.")
    return "ok"
