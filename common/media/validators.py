"""
Media file validation utilities.
"""
import logging
import subprocess
import json
import tempfile
import os
from fastapi import HTTPException, status, UploadFile

from common.utils.config_settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def validate_image_file(file: UploadFile) -> None:
    """
    Validate uploaded image file.
    
    Args:
        file: Uploaded file to validate
        
    Raises:
        HTTPException: If file is invalid (wrong type, too large, etc.)
    """
    # Check file extension
    if not any(file.filename.lower().endswith(ext) for ext in settings.PROFILE_ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(settings.PROFILE_ALLOWED_EXTENSIONS)}"
        )
    
    # Check file size
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning
    
    if file_size > settings.PROFILE_MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size: {settings.PROFILE_MAX_FILE_SIZE // (1024*1024)}MB"
        )


def validate_video_file(file: UploadFile) -> None:
    """
    Validate uploaded video file with duration check using ffprobe.
    
    Args:
        file: Uploaded video file to validate
        
    Raises:
        HTTPException: If file is invalid or exceeds limits
    """
    # Check file extension
    if not any(file.filename.lower().endswith(ext) for ext in settings.VIDEO_ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid video file type. Allowed: {', '.join(settings.VIDEO_ALLOWED_EXTENSIONS)}"
        )
    
    # Check file size
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    
    if file_size > settings.VIDEO_MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Video file too large. Maximum size: {settings.VIDEO_MAX_FILE_SIZE // (1024*1024)}MB"
        )
    
    # Check video duration using ffprobe
    temp_path = None
    try:
        # Save file temporarily to check duration
        with tempfile.NamedTemporaryFile(delete=False, suffix=file.filename[-4:]) as temp_file:
            temp_file.write(file.file.read())
            temp_path = temp_file.name
        
        # Reset file position for later use
        file.file.seek(0)
        
        # Use ffprobe to get video duration
        cmd = [
            'ffprobe',
            '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'json',
            temp_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        
        # Clean up temp file
        os.unlink(temp_path)
        temp_path = None
        
        if result.returncode == 0:
            data = json.loads(result.stdout)
            duration = float(data.get('format', {}).get('duration', 0))
            
            if duration > settings.VIDEO_MAX_DURATION:
                minutes = int(settings.VIDEO_MAX_DURATION / 60)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Video duration too long. Maximum duration: {minutes} minutes"
                )
        else:
            logger.error(f"Invalid video file - ffprobe failed: {result.stderr}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted video file. Please upload a valid video."
            )
            
    except subprocess.TimeoutExpired:
        logger.error("Video duration check timed out - rejecting upload")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video validation timed out. File may be too large or corrupted."
        )
    except FileNotFoundError:
        # ffprobe / ffmpeg is not installed on this host.
        # Clean up the temp file if it was written before the error.
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
        # Log a warning but allow the upload to proceed — extension and file-size
        # checks above already ran successfully. In production, ensure ffmpeg is
        # installed so duration limits are enforced.
        logger.warning(
            "ffprobe not found — skipping video duration check. "
            "Install ffmpeg to enable duration validation."
        )
    except json.JSONDecodeError:
        logger.error("Invalid video file - could not parse ffprobe output")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted video file. Please upload a valid video."
        )
    except Exception as e:
        logger.error(f"Error checking video duration: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to validate video file. Please ensure you are uploading a valid video."
        )


def validate_document_file(file: UploadFile) -> None:
    """
    Validate uploaded document file.
    
    Args:
        file: Uploaded document file to validate
        
    Raises:
        HTTPException: If file is invalid
    """
    # Check file extension
    if not any(file.filename.lower().endswith(ext) for ext in settings.DOCUMENT_ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document file type. Allowed: {', '.join(settings.DOCUMENT_ALLOWED_EXTENSIONS)}"
        )
    
    # Check file size
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    
    if file_size > settings.DOCUMENT_MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document file too large. Maximum size: {settings.DOCUMENT_MAX_FILE_SIZE // (1024*1024)}MB"
        )
