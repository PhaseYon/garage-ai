from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request

from garage_ebay.config import get_settings
from garage_ebay.models import Member, Role
from garage_ebay.routes.deps import SessionDep
from garage_ebay.services.auth import read_email

READING = {"GET", "HEAD"}


def signed_in_email(request: Request) -> str:
    issuer = get_settings().clerk_issuer
    if not issuer:
        raise HTTPException(503, "Logins aren't set up. Add CLERK_ISSUER to apps/api/.env.")
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        email = read_email(bearer or request.cookies.get("__session", ""), issuer)
    except jwt.PyJWTError as error:
        raise HTTPException(401, "Log in again.") from error
    if not email:
        raise HTTPException(503, "Add the email claim to the session token in Clerk.")
    return email


def current_member(request: Request, session: SessionDep) -> Member:
    settings = get_settings()
    if settings.auth == "local":
        return Member(email="this computer", role=Role.ADMIN)
    email = signed_in_email(request)
    if settings.owner_email and email == settings.owner_email.lower():
        return Member(email=email, role=Role.ADMIN)
    member = session.get(Member, email)
    if member is None:
        raise HTTPException(403, "This account hasn't been given access.")
    return member


MemberDep = Annotated[Member, Depends(current_member)]


def check_access(request: Request, member: MemberDep) -> None:
    if member.role is Role.VIEWER and request.method not in READING:
        raise HTTPException(403, "You can look, but not change anything.")


def check_admin(member: MemberDep) -> None:
    if member.role is not Role.ADMIN:
        raise HTTPException(403, "Only an admin can manage people.")
