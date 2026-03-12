import uuid
from fastapi import HTTPException, status, UploadFile

from common.utils.config_settings import get_settings


def generate_random_key() -> str:
    """Generate a random UUID key for S3 uploads."""
    return str(uuid.uuid4())


def validate_document_file(file: UploadFile) -> None:
    """Validate uploaded document file type and size."""
    settings = get_settings()
    if not any(file.filename.lower().endswith(ext) for ext in settings.DOCUMENT_ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(settings.DOCUMENT_ALLOWED_EXTENSIONS)}"
        )
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    if file_size > settings.DOCUMENT_MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size: {settings.DOCUMENT_MAX_FILE_SIZE // (1024*1024)}MB"
        )
