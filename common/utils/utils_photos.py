import logging
import io
import uuid
from datetime import datetime
from typing import List, Optional
from fastapi import HTTPException, status, UploadFile
from PIL import Image, ImageOps
import boto3
from botocore.exceptions import ClientError

from common.utils.config_settings import get_settings

# Set up logging
logger = logging.getLogger(__name__)

# Get application settings
settings = get_settings()

# Initialize S3 client
s3_client = boto3.client('s3')


def validate_image_file(file: UploadFile) -> None:
    """Validate uploaded image file"""
    # Check file extension
    if not any(file.filename.lower().endswith(ext) for ext in settings.PROFILE_ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(settings.PROFILE_ALLOWED_EXTENSIONS)}"
        )
    
    # Reset file position to beginning
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning
    
    if file_size > settings.PROFILE_MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size: {settings.PROFILE_MAX_FILE_SIZE // (1024*1024)}MB"
        )


def process_image(image_data: bytes, size: tuple, quality: int = 85) -> bytes:
    """Process image: resize, optimize, convert to WebP"""
    try:
        # Open image
        image = Image.open(io.BytesIO(image_data))
        
        # Handle EXIF orientation
        image = ImageOps.exif_transpose(image)
        
        # Convert to RGB if necessary (for WebP conversion)
        if image.mode in ("RGBA", "P"):
            image = image.convert("RGB")
        
        # Resize image maintaining aspect ratio
        image.thumbnail(size, Image.Resampling.LANCZOS)
        
        # Create a square canvas and center the image
        canvas = Image.new("RGB", size, (255, 255, 255))  # White background
        
        # Calculate position to center the image
        x = (size[0] - image.size[0]) // 2
        y = (size[1] - image.size[1]) // 2
        canvas.paste(image, (x, y))
        
        # Save as WebP
        output_buffer = io.BytesIO()
        canvas.save(output_buffer, format="WebP", quality=quality, optimize=True)
        
        return output_buffer.getvalue()
        
    except Exception as e:
        logger.error(f"Error processing image: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file or processing error"
        )


def upload_photo_to_s3(file_data: bytes, key: str, content_type: str = "image/webp") -> bool:
    """Upload photo file to S3"""
    try:
        s3_client.put_object(
            Bucket=settings.DATASTORE_BUCKET,
            Key=key,
            Body=file_data,
            ContentType=content_type,
            Metadata={
                "uploaded_at": datetime.utcnow().isoformat()
            }
        )
        return True
    except ClientError as e:
        logger.error(f"Error uploading to S3: {str(e)}")
        return False


def list_profile_objects(prefix: str) -> List[str]:
    """List all existing profile photo objects with a given prefix"""
    try:
        bucket = settings.DATASTORE_BUCKET
        
        logger.info(f"Listing objects in bucket={bucket}, prefix={prefix}")
        
        response = s3_client.list_objects_v2(
            Bucket=bucket,
            Prefix=prefix
        )
        
        objects = []
        if 'Contents' in response:
            objects = [obj['Key'] for obj in response['Contents']]
            logger.info(f"Found {len(objects)} existing objects: {objects}")
        else:
            logger.info("No existing objects found")
        
        return objects
        
    except ClientError as e:
        logger.error(f"Error listing S3 objects: {str(e)}")
        return []
    except Exception as e:
        logger.error(f"Unexpected error listing S3 objects: {str(e)}")
        return []


def delete_s3_objects(object_keys: List[str]) -> None:
    """Delete multiple S3 objects"""
    if not object_keys:
        logger.info("No objects to delete")
        return
    
    try:
        bucket = settings.DATASTORE_BUCKET
        logger.info(f"Deleting {len(object_keys)} objects from bucket={bucket}")
        
        # Prepare delete request (batch delete for efficiency)
        delete_objects = {'Objects': [{'Key': key} for key in object_keys]}
        
        response = s3_client.delete_objects(
            Bucket=bucket,
            Delete=delete_objects
        )
        
        # Log results
        if 'Deleted' in response:
            deleted_count = len(response['Deleted'])
            logger.info(f"Successfully deleted {deleted_count} objects")
            for deleted in response['Deleted']:
                logger.info(f"Deleted: {deleted['Key']}")
        
        if 'Errors' in response:
            error_count = len(response['Errors'])
            logger.error(f"Failed to delete {error_count} objects")
            for error in response['Errors']:
                logger.error(f"Delete error - Key: {error['Key']}, Code: {error['Code']}, Message: {error['Message']}")
                
    except ClientError as e:
        logger.error(f"Error deleting S3 objects: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error deleting S3 objects: {str(e)}")


def generate_random_key() -> str:
    """Generate a random key for photo uploads"""
    return str(uuid.uuid4())


def get_user_profile_prefix(user_id: int) -> str:
    """Get S3 prefix for user profile photos"""
    return settings.get_public_s3_key(f"user_profile/{user_id}/")


def get_site_profile_prefix(kitsa_id: str) -> str:
    """Get S3 prefix for site profile photos"""
    return settings.get_public_s3_key(f"site_profile/{kitsa_id}/")


def get_org_profile_prefix(org_id: int) -> str:
    """Get S3 prefix for organization profile photo (logo)"""
    return settings.get_public_s3_key(f"org_profile/{org_id}/")


def get_org_photos_prefix(org_id: int) -> str:
    """Get S3 prefix for organization gallery photos"""
    return settings.get_public_s3_key(f"org_photos/{org_id}/")