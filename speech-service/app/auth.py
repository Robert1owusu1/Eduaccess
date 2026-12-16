"""Verifies Supabase access tokens.

Supports both Supabase signing modes:
- asymmetric signing keys (ES256/RS256) via the project's JWKS endpoint, and
- legacy shared-secret HS256 tokens.
"""

from __future__ import annotations

import hmac
from dataclasses import dataclass

import jwt
from jwt import PyJWKClient

from .config import Settings
from .errors import Forbidden, Unauthorized


@dataclass(frozen=True)
class Principal:
    user_id: str
    app_role: str  # "learner" | "teacher" | "admin" (from app_metadata, set server-side)
    token: str  # forwarded to Supabase so RLS applies to the user's own reads

    @property
    def is_learner(self) -> bool:
        return self.app_role == "learner"


class TokenVerifier:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._jwks = PyJWKClient(settings.jwks_url, cache_keys=True, lifespan=3600) if settings.jwks_url else None

    def verify(self, authorization: str | None) -> Principal:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise Unauthorized("missing bearer token")
        token = authorization.split(" ", 1)[1].strip()
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise Unauthorized("malformed token") from exc

        alg = header.get("alg")
        try:
            if alg == "HS256":
                secret = self._settings.supabase_jwt_secret
                if secret is None:
                    raise Unauthorized("HS256 tokens are not accepted by this deployment")
                key = secret.get_secret_value()
            elif alg in ("ES256", "RS256") and self._jwks is not None:
                key = self._jwks.get_signing_key_from_jwt(token).key
            else:
                raise Unauthorized("unsupported token algorithm")
            claims = jwt.decode(
                token,
                key,
                algorithms=[alg],
                audience=self._settings.jwt_audience,
                options={"require": ["exp", "sub"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise Unauthorized("token expired", code="token_expired") from exc
        except jwt.PyJWTError as exc:
            raise Unauthorized("invalid token") from exc

        app_role = (claims.get("app_metadata") or {}).get("role", "teacher")
        return Principal(user_id=claims["sub"], app_role=str(app_role), token=token)


def require_admin(settings: Settings, authorization: str | None) -> None:
    expected = settings.admin_token.get_secret_value() if settings.admin_token else None
    supplied = authorization.split(" ", 1)[1].strip() if authorization and " " in authorization else ""
    if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
        raise Forbidden("admin token required")
