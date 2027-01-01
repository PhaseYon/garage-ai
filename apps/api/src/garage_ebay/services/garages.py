from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import InstrumentedAttribute, Session, joinedload

from garage_ebay.config import get_settings
from garage_ebay.models import Garage, Member, Role
from garage_ebay.services.items import ItemRuleError

LOCAL_EMAIL = "this computer"
FIRST_GARAGE = "My garage"
NEEDS_AN_OWNER = "A garage needs at least one owner. Make someone else an owner first."


def app_owner() -> str:
    settings = get_settings()
    return LOCAL_EMAIL if settings.auth == "local" else (settings.owner_email or "").lower()


def count_up(session: Session, garage: Garage, last: InstrumentedAttribute[int]) -> int:
    return session.execute(
        update(Garage).where(Garage.id == garage.id).values({last: last + 1}).returning(last)
    ).scalar_one()


def next_number(session: Session, garage: Garage) -> int:
    return count_up(session, garage, Garage.last_number)


def next_batch(session: Session, garage: Garage) -> int:
    return count_up(session, garage, Garage.last_batch)


def find_memberships(session: Session, email: str) -> Sequence[Member]:
    return session.scalars(
        select(Member)
        .where(Member.email == email)
        .options(joinedload(Member.garage))
        .order_by(Member.role != Role.ADMIN, Member.garage_id)
    ).all()


def open_garages(session: Session, email: str) -> Sequence[Member]:
    found = find_memberships(session, email)
    if not found and email == app_owner():
        session.execute(select(func.pg_advisory_xact_lock(func.hashtext(email))))
        found = find_memberships(session, email) or [start_garage(session, FIRST_GARAGE, email)]
    return found


def start_garage(session: Session, name: str, email: str) -> Member:
    member = Member(email=email, role=Role.ADMIN, garage=Garage(name=name))
    session.add(member)
    session.commit()
    return member


def join(session: Session, member: Member) -> None:
    member.joined_at = datetime.now(UTC)
    session.commit()


def list_people(session: Session, garage: Garage) -> Sequence[Member]:
    return session.scalars(
        select(Member)
        .where(Member.garage_id == garage.id)
        .order_by(Member.role != Role.ADMIN, Member.email)
    ).all()


def save_person(session: Session, garage: Garage, email: str, role: Role) -> None:
    if role is not Role.ADMIN:
        keep_an_owner(session, garage, email)
    session.merge(Member(garage_id=garage.id, email=email, role=role))
    session.commit()


def remove_person(session: Session, garage: Garage, email: str) -> None:
    keep_an_owner(session, garage, email)
    session.execute(delete(Member).where(Member.garage_id == garage.id, Member.email == email))
    session.commit()


def keep_an_owner(session: Session, garage: Garage, leaving: str) -> None:
    owners = session.scalars(
        select(Member.email)
        .where(Member.garage_id == garage.id, Member.role == Role.ADMIN)
        .with_for_update()
    ).all()
    if list(owners) == [leaving]:
        raise ItemRuleError(NEEDS_AN_OWNER)
