import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Response

from garage_ebay.models import Export
from garage_ebay.routes.deps import SessionDep, find
from garage_ebay.schemas import ExportRead
from garage_ebay.services import exports as export_service

router = APIRouter(prefix="/exports", tags=["exports"])


@router.post("", status_code=201, response_model=ExportRead)
def create(session: SessionDep) -> Export:
    return export_service.create_export(session)


@router.get("", response_model=list[ExportRead])
def list_exports(session: SessionDep) -> Sequence[Export]:
    return export_service.list_exports(session)


@router.get("/{export_id}/file")
def download(export_id: uuid.UUID, session: SessionDep) -> Response:
    export = find(session, Export, export_id)
    disposition = f'attachment; filename="{export_service.file_name(export)}"'
    return Response(
        export.content, media_type="text/csv", headers={"Content-Disposition": disposition}
    )
