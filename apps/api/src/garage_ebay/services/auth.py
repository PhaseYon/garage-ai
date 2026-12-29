from functools import lru_cache

import jwt

from garage_ebay.config import get_settings


@lru_cache
def signing_keys(issuer: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json")


def read_email(token: str, issuer: str) -> str | None:
    claims = jwt.decode(
        token,
        signing_keys(issuer).get_signing_key_from_jwt(token).key,
        algorithms=["RS256"],
        issuer=issuer,
        leeway=10,
        options={"require": ["exp", "iss", "sub"]},
    )
    site = get_settings().web_url
    if claims.get("azp", site) != site or claims.get("sts") == "pending":
        raise jwt.InvalidTokenError
    email = claims.get("email")
    return email.lower() if isinstance(email, str) else None
