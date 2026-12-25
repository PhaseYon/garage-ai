import uuid

from fastapi import APIRouter, HTTPException, Response, status

from garage_ebay.routes.deps import SessionDep
from garage_ebay.schemas import ExportRead
from garage_ebay.services import exports as export_service

router = APIRouter(prefix="/exports", tags=["exports"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ExportRead)
def create(session: SessionDep) -> ExportRead:
    return ExportRead.model_validate(export_service.create_export(session))


@router.get("", response_model=list[ExportRead])
def list_exports(session: SessionDep) -> list[ExportRead]:
    return [ExportRead.model_validate(e) for e in export_service.list_exports(session)]


@router.get("/{export_id}/file")
def download(export_id: uuid.UUID, session: SessionDep) -> Response:
    export = export_service.get_export(session, export_id)
    if export is None:
        raise HTTPException(status_code=404, detail="Export not found")
    return Response(
        export.content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{export_service.file_name(export)}"'
        },
    )
