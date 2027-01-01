from collections.abc import Sequence

from fastapi import APIRouter, Depends, Response

from garage_ebay.models import Export
from garage_ebay.routes.access import GarageDep, check_owner
from garage_ebay.routes.deps import SessionDep
from garage_ebay.routes.find import ExportDep, find_items
from garage_ebay.schemas import ExportRead, NewExport
from garage_ebay.services import exports as export_service

router = APIRouter(prefix="/exports", tags=["exports"])
OWNER_ONLY = [Depends(check_owner)]


@router.post("", status_code=201, response_model=ExportRead, dependencies=OWNER_ONLY)
def create(body: NewExport, garage: GarageDep, session: SessionDep) -> Export:
    items = find_items(session, garage, body.ids)
    return export_service.create_export(session, garage, items)


@router.get("", response_model=list[ExportRead])
def list_exports(garage: GarageDep, session: SessionDep) -> Sequence[Export]:
    return export_service.list_exports(session, garage)


@router.get("/{export_id}/file")
def download(export: ExportDep) -> Response:
    return Response(export.content, media_type="text/csv")


@router.delete("/{export_id}", status_code=204, dependencies=OWNER_ONLY)
def undo(export: ExportDep, session: SessionDep) -> None:
    export_service.undo_export(session, export)
