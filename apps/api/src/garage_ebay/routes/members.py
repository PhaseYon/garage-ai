from collections.abc import Sequence

from fastapi import APIRouter, Depends

from garage_ebay.models import Member
from garage_ebay.routes.access import GarageDep, check_owner
from garage_ebay.routes.deps import SessionDep
from garage_ebay.schemas import Invited, MemberRead, MemberUpdate
from garage_ebay.services.garages import list_people, remove_person, save_person
from garage_ebay.services.invites import send_invite
from garage_ebay.services.limits import INVITES

router = APIRouter(prefix="/members", tags=["members"], dependencies=[Depends(check_owner)])


@router.get("", response_model=list[MemberRead])
def list_members(garage: GarageDep, session: SessionDep) -> Sequence[Member]:
    return list_people(session, garage)


@router.put("")
def save(body: MemberUpdate, garage: GarageDep, session: SessionDep) -> Invited:
    if body.invite:
        INVITES.spend(session, garage.id)
    save_person(session, garage, body.email, body.role)
    return Invited(emailed=send_invite(body.email) if body.invite else None)


@router.delete("/{email}", status_code=204)
def remove(email: str, garage: GarageDep, session: SessionDep) -> None:
    remove_person(session, garage, email.lower())
