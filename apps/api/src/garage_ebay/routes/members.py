from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from garage_ebay.models import Member
from garage_ebay.routes.access import MemberDep, check_admin
from garage_ebay.routes.deps import SessionDep
from garage_ebay.schemas import MemberModel, MemberUpdate

router = APIRouter(tags=["members"])
admin = APIRouter(prefix="/members", dependencies=[Depends(check_admin)])


@router.get("/me", response_model=MemberModel)
def read_me(member: MemberDep) -> Member:
    return member


@admin.get("", response_model=list[MemberModel])
def list_members(session: SessionDep) -> Sequence[Member]:
    return session.scalars(select(Member).order_by(Member.email)).all()


@admin.put("")
def save(body: MemberUpdate, session: SessionDep) -> MemberUpdate:
    session.merge(Member(email=body.email, role=body.role))
    session.commit()
    return body


@admin.delete("/{email}", status_code=204)
def remove(email: str, session: SessionDep) -> None:
    member = session.get(Member, email.lower())
    if member is None:
        raise HTTPException(404, "Person not found")
    session.delete(member)
    session.commit()


router.include_router(admin)
