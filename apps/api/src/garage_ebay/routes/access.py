from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request

from garage_ebay.config import get_settings
from garage_ebay.models import Garage, Member, Role
from garage_ebay.routes.deps import SessionDep
from garage_ebay.services.auth import read_email
from garage_ebay.services.garages import LOCAL_EMAIL, join, open_garages
from garage_ebay.services.limits import REQUESTS

READING = {"GET", "HEAD"}
GARAGE_HEADER = "X-Garage"


def signed_in_email(request: Request, session: SessionDep) -> str:
    settings = get_settings()
    if settings.auth == "local":
        return LOCAL_EMAIL
    if not settings.clerk_issuer:
        raise HTTPException(503, "Logins aren't set up. Add CLERK_ISSUER to apps/api/.env.")
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        email = read_email(bearer or request.cookies.get("__session", ""), settings.clerk_issuer)
    except jwt.PyJWTError as error:
        raise HTTPException(401, "Log in again.") from error
    if not email:
        raise HTTPException(503, "Add the email claim to the session token in Clerk.")
    REQUESTS.spend(session, email)
    return email


EmailDep = Annotated[str, Depends(signed_in_email)]


def current_member(request: Request, email: EmailDep, session: SessionDep) -> Member:
    wanted = request.headers.get(GARAGE_HEADER)
    for member in open_garages(session, email):
        if not wanted or str(member.garage_id) == wanted:
            if member.joined_at is None:
                join(session, member)
            return member
    raise HTTPException(403, "This account hasn't been given access to this garage.")


MemberDep = Annotated[Member, Depends(current_member)]


def check_access(request: Request, member: MemberDep) -> None:
    if member.role is Role.VIEWER and request.method not in READING:
        raise HTTPException(403, "You can look, but not change anything.")


def check_owner(member: MemberDep) -> None:
    if member.role is not Role.ADMIN:
        raise HTTPException(403, "Only an owner of this garage can do that.")


def current_garage(member: MemberDep) -> Garage:
    return member.garage


GarageDep = Annotated[Garage, Depends(current_garage)]
