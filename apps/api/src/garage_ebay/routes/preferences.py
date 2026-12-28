from fastapi import APIRouter

from garage_ebay.models import Preferences
from garage_ebay.routes.deps import SessionDep
from garage_ebay.schemas import PreferencesModel
from garage_ebay.services.items import get_preferences

router = APIRouter(prefix="/preferences", tags=["preferences"])


@router.get("", response_model=PreferencesModel)
def read(session: SessionDep) -> Preferences:
    return get_preferences(session)


@router.put("")
def update(body: PreferencesModel, session: SessionDep) -> PreferencesModel:
    get_preferences(session).discount_percent = body.discount_percent
    session.commit()
    return body
