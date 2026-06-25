import logging
import tempfile
from typing import Annotated

import aiofiles
from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.libs.b2 import b2_upload_file
from app.models.user import User
from app.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

CHUNK_SIZE = 1024 * 1024  # 1 MB


@router.post("/upload", status_code=201)
async def upload_file(
    file: UploadFile,
    current_user: Annotated[User, Depends(get_current_user)],
):
    try:
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp_path = tmp.name
            async with aiofiles.open(tmp_path, "wb") as out:
                while chunk := await file.read(CHUNK_SIZE):
                    await out.write(chunk)
            file_url = b2_upload_file(local_file=tmp_path, file_name=file.filename)
    except Exception as exc:  # noqa: BLE001
        logger.error("Upload failed", extra={"error": str(exc)})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error uploading the file",
        ) from exc

    return {"detail": f"Successfully uploaded {file.filename}", "file_url": file_url}
