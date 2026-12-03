from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import EmployeeDB, UploadedFileDB, UserDB
from .auth import get_current_user

router = APIRouter(prefix="/files", tags=["File handling"])

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_FILE_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
FILE_SIGNATURES = {
    ".pdf": b"%PDF-",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: Annotated[UploadFile, File(description="PDF or image, up to 5 MB")],
    current_user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    original_filename = (file.filename or "uploaded-file").replace("\\", "/")
    original_filename = original_filename.rsplit("/", 1)[-1]
    file_extension = Path(original_filename).suffix.lower()

    if file_extension not in ALLOWED_FILE_TYPES:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF, PNG, and JPG files are allowed",
        )

    expected_content_type = ALLOWED_FILE_TYPES[file_extension]
    if file.content_type != expected_content_type:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The uploaded file content type does not match its extension",
        )

    try:
        file_header = await file.read(8)
        await file.seek(0)
        if not file_header.startswith(FILE_SIGNATURES[file_extension]):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="The uploaded file content does not match its extension",
            )

        file_data = await file.read(MAX_FILE_SIZE_BYTES + 1)
    finally:
        await file.close()

    file_size = len(file_data)
    if file_size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File must be 5 MB or smaller",
        )
    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty",
        )
    if len(original_filename) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The filename must be 255 characters or fewer",
        )

    uploaded_file = UploadedFileDB(
        owner_user_id=current_user.user_id,
        original_filename=original_filename,
        content_type=expected_content_type,
        size_bytes=file_size,
        file_data=file_data,
    )
    db.add(uploaded_file)
    db.commit()
    db.refresh(uploaded_file)

    return {
        "file_id": uploaded_file.file_id,
        "original_filename": original_filename,
        "content_type": uploaded_file.content_type,
        "size_bytes": file_size,
    }


@router.get("/{file_id}")
def download_file(
    file_id: int,
    current_user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    uploaded_file = db.get(UploadedFileDB, file_id)
    if uploaded_file is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    if uploaded_file.owner_user_id != current_user.user_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not allowed to download this file",
        )

    return Response(
        content=uploaded_file.file_data,
        media_type=uploaded_file.content_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename*=UTF-8''{quote(uploaded_file.original_filename, safe='')}"
            )
        },
    )


@router.get("/{file_id}/preview")
def preview_profile_photo(
    file_id: int,
    current_user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    uploaded_file = db.get(UploadedFileDB, file_id)
    if uploaded_file is None or uploaded_file.content_type not in {"image/png", "image/jpeg"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")

    is_employee_photo = (
        db.query(EmployeeDB.employee_id)
        .filter(EmployeeDB.profile_photo_file_id == file_id)
        .first()
        is not None
    )
    if (
        not is_employee_photo
        and uploaded_file.owner_user_id != current_user.user_id
        and current_user.role != "admin"
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not allowed to view this photo")

    return Response(
        content=uploaded_file.file_data,
        media_type=uploaded_file.content_type,
        headers={"Content-Disposition": "inline"},
    )
