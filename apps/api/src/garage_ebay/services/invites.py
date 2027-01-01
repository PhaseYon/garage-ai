import logging

import httpx

from garage_ebay.config import get_settings

CLERK_INVITES = "https://api.clerk.com/v1/invitations"

logger = logging.getLogger(__name__)


def send_invite(email: str) -> bool:
    settings = get_settings()
    if not settings.clerk_secret_key:
        return False
    try:
        response = httpx.post(
            CLERK_INVITES,
            headers={"Authorization": f"Bearer {settings.clerk_secret_key}"},
            json={
                "email_address": email,
                "redirect_url": f"{settings.web_url}/join",
                "ignore_existing": True,
            },
            timeout=10,
        )
    except httpx.HTTPError as error:
        logger.warning("Clerk can't be reached: %r", error)
        return False
    if not response.is_success:
        logger.warning("Clerk refused an invite with status %s", response.status_code)
    return response.is_success
