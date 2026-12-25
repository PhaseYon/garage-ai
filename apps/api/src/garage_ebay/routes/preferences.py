from fastapi import APIRouter

from garage_ebay.routes.deps import SessionDep
from garage_ebay.schemas import PreferencesModel
from garage_ebay.services.items import get_preferences

router = APIRouter(prefix="/preferences", tags=["preferences"])


@router.get("", response_model=PreferencesModel)
def read(session: SessionDep) -> PreferencesModel:
    return PreferencesModel.model_validate(get_preferences(session))


@router.put("", response_model=PreferencesModel)
def update(body: PreferencesModel, session: SessionDep) -> PreferencesModel:
    preferences = get_preferences(session)
    preferences.discount_percent = body.discount_percent
    preferences.label_cost = body.label_cost
    session.commit()
    return body
