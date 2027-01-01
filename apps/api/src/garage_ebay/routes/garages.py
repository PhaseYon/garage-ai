from fastapi import APIRouter, Depends, HTTPException

from garage_ebay.config import get_settings
from garage_ebay.models import Garage
from garage_ebay.routes.access import EmailDep, GarageDep, check_owner
from garage_ebay.routes.deps import SessionDep
from garage_ebay.schemas import GarageRead, GarageUpdate, Invited, Me, MyGarage, NewGarage
from garage_ebay.services.exports import goes_live
from garage_ebay.services.garages import app_owner, open_garages, start_garage
from garage_ebay.services.invites import send_invite
from garage_ebay.services.limits import INVITES

router = APIRouter(tags=["garages"])


@router.get("/me")
def read_me(email: EmailDep, session: SessionDep) -> Me:
    return Me(
        email=email,
        has_logins=get_settings().auth == "clerk",
        starts_garages=email == app_owner(),
        goes_live=goes_live(),
        garages=[MyGarage.model_validate(member) for member in open_garages(session, email)],
    )


@router.post("/garages", status_code=201)
def start(body: NewGarage, email: EmailDep, session: SessionDep) -> Invited:
    if email != app_owner():
        raise HTTPException(403, "Only the owner of this app can start garages for now.")
    if not body.email:
        start_garage(session, body.name, email)
        return Invited()
    INVITES.spend(session, email)
    start_garage(session, body.name, body.email)
    return Invited(emailed=send_invite(body.email))


@router.patch("/garage", response_model=GarageRead, dependencies=[Depends(check_owner)])
def update(body: GarageUpdate, garage: GarageDep, session: SessionDep) -> Garage:
    for name, value in body.model_dump(exclude_unset=True).items():
        setattr(garage, name, value)
    session.commit()
    return garage
