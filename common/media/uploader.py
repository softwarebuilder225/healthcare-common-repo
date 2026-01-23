"""
High-level media uploader that coordinates validation, processing, and storage.
"""
import logging
import uuid
from dataclasses import dataclass
from typing import List, Optional, Dict, Callable
from fastapi import HTTPException, status, UploadFile

from common.utils.config_settings import get_settings
from .validators import validate_image_file, validate_video_file, validate_document_file
from .processors import process_image, process_video, MediaVariant
from .storage import S3MediaStorage, MediaUploadResult

logger = logging.getLogger(__name__)
settings = get_settings()


# Predefined media category configurations
def get_media_variants(media_category: str, media_type: str = "image") -> List[MediaVariant]:
    """
    Get predefined media variants based on media category and type.
    
    Args:
        media_category: Category of media - 'profile', 'gallery', 'qrcode', 'full_size', 'video_original', 'video_compressed'
        media_type: Type of media - 'image', 'video', etc.
        
    Returns:
        List of MediaVariant configurations
    """
    settings = get_settings()
    
    # Image configurations
    image_configurations = {
        "profile": [
            MediaVariant("original", settings.PROFILE_ORIGINAL_MAX_SIZE, 90),
            MediaVariant("thumbnail", settings.PROFILE_THUMBNAIL_SIZES["small"], 80),
            MediaVariant("medium", settings.PROFILE_THUMBNAIL_SIZES["medium"], 80)
        ],
        "gallery": [
            MediaVariant("original", settings.PROFILE_ORIGINAL_MAX_SIZE, 90),
            MediaVariant("thumbnail", settings.PROFILE_THUMBNAIL_SIZES["small"], 80),
            MediaVariant("medium", settings.PROFILE_THUMBNAIL_SIZES["medium"], 80)
        ],
        "qrcode": [
            MediaVariant("original", (1024, 1024), 100)
        ],
        "full_size": [
            MediaVariant("original", settings.PROFILE_ORIGINAL_MAX_SIZE, 95)
        ]
    }
    
    # Video configurations - multiple resolution variants for adaptive streaming
    video_configurations = {
        "video_original": [],  # Upload as-is, no processing
        "video_hd": [
            MediaVariant("1080p", settings.VIDEO_RESOLUTIONS["1080p"], settings.VIDEO_QUALITY_PRESETS["high"]),
            MediaVariant("720p", settings.VIDEO_RESOLUTIONS["720p"], settings.VIDEO_QUALITY_PRESETS["medium"]),
            MediaVariant("480p", settings.VIDEO_RESOLUTIONS["480p"], settings.VIDEO_QUALITY_PRESETS["low"])
        ],
        "video_compressed": [
            MediaVariant("720p", settings.VIDEO_RESOLUTIONS["720p"], settings.VIDEO_QUALITY_PRESETS["low"]),
            MediaVariant("480p", settings.VIDEO_RESOLUTIONS["480p"], settings.VIDEO_QUALITY_PRESETS["compressed"])
        ],
        "video_social": [
            MediaVariant("720p", settings.VIDEO_RESOLUTIONS["720p"], settings.VIDEO_QUALITY_PRESETS["medium"])
        ]
    }
    
    if media_type == "image":
        return image_configurations.get(media_category, [])
    elif media_type == "video":
        return video_configurations.get(media_category, [])
    else:
        return []


@dataclass
class MediaUploadRequest:
    """Request to upload media file(s)"""
    file: UploadFile
    media_type: str  # image, video, document, pdf
    base_path: str  # e.g., "social/posts/user/123" or "site_profile/456"
    metadata: Optional[Dict[str, str]] = None
    access_level: str = "public"  # "public" or "private" - determines S3 path prefix
    media_category: Optional[str] = None  # Images: "profile", "gallery", "qrcode", "full_size" | Videos: "video_original", "video_compressed"


@dataclass
class UploadResult:
    """Result of media upload with convenient access to variant URLs"""
    variant_urls: Dict[str, str]  # Map of variant name to cloudfront_path
    results: Dict[str, MediaUploadResult]  # Full MediaUploadResult objects


class MediaUploader:
    """
    Unified media uploader for all media types across the application.
    Handles validation, processing, and storage with cleanup on failure.
    """
    
    def __init__(self):
        self.storage = S3MediaStorage()
        self.validators = {
            "image": validate_image_file,
            "video": validate_video_file,
            "document": validate_document_file,
            "pdf": validate_document_file,
        }
    
    async def upload_single(
        self,
        request: MediaUploadRequest
    ) -> UploadResult:
        """
        Upload a single media file with all its variants.
        
        Args:
            request: Media upload request
            
        Returns:
            UploadResult with variant_urls dict for easy access
            
        Raises:
            HTTPException: If validation or upload fails
        """
        # Validate file
        validator = self.validators.get(request.media_type)
        if not validator:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported media type: {request.media_type}"
            )
        
        validator(request.file)
        
        # For images, require media_category
        if request.media_type == "image":
            if not request.media_category:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="For image uploads, 'media_category' must be provided (e.g., 'profile', 'gallery', 'qrcode', 'full_size')"
                )
            
            # Get variants from media_category
            variants = get_media_variants(request.media_category, media_type="image")
            logger.info(f"Using {len(variants)} variants for media_category='{request.media_category}'")
        elif request.media_type == "video":
            # Videos can optionally use media_category for future processing
            if request.media_category:
                variants = get_media_variants(request.media_category, media_type="video")
                logger.info(f"Video category '{request.media_category}' specified (variants: {len(variants)})")
            else:
                variants = None
        else:
            variants = None
        
        # Read file data
        file_data = await request.file.read()
        file_size = len(file_data)
        
        # Generate unique upload key
        upload_key = str(uuid.uuid4())
        
        results = {}
        uploaded_keys = []
        
        try:
            if request.media_type == "image" and variants:
                # Process and upload image variants
                for variant in variants:
                    processed_data = process_image(
                        file_data,
                        variant.size,
                        quality=variant.quality
                    )
                    
                    # Build S3 path
                    cloudfront_path = f"{request.access_level}/{request.base_path}/{upload_key}/photo_{variant.name}.webp"
                    s3_key = f"{request.access_level}/{request.base_path}/{upload_key}/photo_{variant.name}.webp"
                    
                    # Upload to S3
                    if not self.storage.upload(processed_data, s3_key, "image/webp", request.metadata):
                        raise HTTPException(
                            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Failed to upload {variant.name} image variant"
                        )
                    
                    uploaded_keys.append(s3_key)
                    
                    results[variant.name] = MediaUploadResult(
                        cloudfront_path=cloudfront_path,
                        s3_key=s3_key,
                        file_size=len(processed_data),
                        mime_type="image/webp",
                        variant_name=variant.name
                    )
                    
                    logger.info(f"Uploaded {variant.name} variant: {cloudfront_path}")
            
            elif request.media_type == "video" and variants:
                # Process and upload video variants (when video processing is configured)
                for variant in variants:
                    processed_data = process_video(
                        file_data,
                        variant.size,
                        quality=variant.quality
                    )
                    
                    # Build S3 path - use mp4 extension for processed videos
                    cloudfront_path = f"{request.access_level}/{request.base_path}/{upload_key}/video_{variant.name}.mp4"
                    s3_key = f"{request.access_level}/{request.base_path}/{upload_key}/video_{variant.name}.mp4"
                    
                    # Upload to S3
                    if not self.storage.upload(processed_data, s3_key, "video/mp4", request.metadata):
                        raise HTTPException(
                            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Failed to upload {variant.name} video variant"
                        )
                    
                    uploaded_keys.append(s3_key)
                    
                    results[variant.name] = MediaUploadResult(
                        cloudfront_path=cloudfront_path,
                        s3_key=s3_key,
                        file_size=len(processed_data),
                        mime_type="video/mp4",
                        variant_name=variant.name
                    )
                    
                    logger.info(f"Uploaded {variant.name} video variant: {cloudfront_path}")
            
            elif request.media_type == "video":
                # Upload video as-is (no processing)
                mime_type = self._get_mime_type(request.file.filename)
                cloudfront_path = f"{request.access_level}/{request.base_path}/{upload_key}/{request.file.filename}"
                s3_key = f"{request.access_level}/{request.base_path}/{upload_key}/{request.file.filename}"
                
                if not self.storage.upload(file_data, s3_key, mime_type, request.metadata):
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Failed to upload video file"
                    )
                
                uploaded_keys.append(s3_key)
                
                results["original"] = MediaUploadResult(
                    cloudfront_path=cloudfront_path,
                    s3_key=s3_key,
                    file_size=file_size,
                    mime_type=mime_type
                )
                
                logger.info(f"Uploaded video: {cloudfront_path}")
            
            elif request.media_type in ["document", "pdf"]:
                # Upload document as-is
                mime_type = self._get_mime_type(request.file.filename)
                cloudfront_path = f"{request.access_level}/{request.base_path}/{upload_key}/{request.file.filename}"
                s3_key = f"{request.access_level}/{request.base_path}/{upload_key}/{request.file.filename}"
                
                if not self.storage.upload(file_data, s3_key, mime_type, request.metadata):
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Failed to upload document file"
                    )
                
                uploaded_keys.append(s3_key)
                
                results["original"] = MediaUploadResult(
                    cloudfront_path=cloudfront_path,
                    s3_key=s3_key,
                    file_size=file_size,
                    mime_type=mime_type
                )
                
                logger.info(f"Uploaded document: {cloudfront_path}")
            
            # Build variant_urls dict for convenient access
            variant_urls = {name: result.cloudfront_path for name, result in results.items()}
            
            return UploadResult(
                variant_urls=variant_urls,
                results=results
            )
            
        except Exception as e:
            # Cleanup uploaded files on failure
            if uploaded_keys:
                logger.error(f"Upload failed, cleaning up {len(uploaded_keys)} uploaded files")
                self.storage.delete_objects(uploaded_keys)
            raise
    
    async def upload_batch(
        self,
        requests: List[MediaUploadRequest]
    ) -> List[UploadResult]:
        """
        Upload multiple media files.
        
        Args:
            requests: List of media upload requests
            
        Returns:
            List of UploadResult objects for each upload
            
        Note:
            Cleans up all uploaded files if any upload fails.
        """
        results = []
        all_uploaded_keys = []
        
        try:
            for request in requests:
                upload_result = await self.upload_single(request)
                results.append(upload_result)
                
                # Track all keys for cleanup
                for variant_result in upload_result.results.values():
                    all_uploaded_keys.append(variant_result.s3_key)
            
            return results
            
        except Exception as e:
            # Cleanup all uploaded files on any failure
            if all_uploaded_keys:
                logger.error(f"Batch upload failed, cleaning up {len(all_uploaded_keys)} uploaded files")
                self.storage.delete_objects(all_uploaded_keys)
            raise
    
    def cleanup_old_media(
        self,
        base_path: str,
        access_level: str = "public",
        exclude_keys: Optional[List[str]] = None
    ) -> bool:
        """
        Delete all S3 objects under a given path, optionally excluding specific keys.
        Useful for cleaning up old media when uploading replacements.
        
        This is more robust than tracking individual URLs in the database because:
        - Handles DB/S3 sync issues (orphaned files)
        - Cleans up all variants even if configuration changed
        - Removes any manually uploaded or leftover files
        
        Args:
            base_path: Base path without access_level prefix (e.g., "org_logo/org-123")
            access_level: Access level prefix ("public" or "private")
            exclude_keys: Optional list of S3 keys to preserve (full keys including prefix)
            
        Returns:
            True if cleanup was successful
            
        Example:
            # Delete all old org logo files
            uploader.cleanup_old_media("org_logo/org-123", access_level="public")
            
            # Delete old files but keep newly uploaded ones
            uploader.cleanup_old_media(
                "org_logo/org-123",
                access_level="public",
                exclude_keys=["public/org_logo/org-123/new-uuid/photo_original.webp"]
            )
        """
        try:
            # Build full S3 prefix
            s3_prefix = f"{access_level}/{base_path}/"
            
            # List all objects under this prefix
            all_objects = self.storage.list_objects(s3_prefix)
            
            if not all_objects:
                logger.info(f"No objects found to clean up at {s3_prefix}")
                return True
            
            logger.info(f"Found {len(all_objects)} total objects at {s3_prefix}")
            
            # Filter out excluded keys
            objects_to_delete = []
            exclude_set = set(exclude_keys or [])
            
            for obj_key in all_objects:
                if obj_key not in exclude_set:
                    objects_to_delete.append(obj_key)
                else:
                    logger.info(f"Preserving excluded key: {obj_key}")
            
            if not objects_to_delete:
                logger.info(f"No objects to delete after filtering (all {len(all_objects)} excluded)")
                return True
            
            # Delete the objects
            logger.info(f"Deleting {len(objects_to_delete)} old objects from {s3_prefix}")
            success = self.storage.delete_objects(objects_to_delete)
            
            if success:
                logger.info(f"Successfully cleaned up {len(objects_to_delete)} old objects")
            else:
                logger.error(f"Failed to clean up objects at {s3_prefix}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error cleaning up old media at {base_path}: {str(e)}")
            return False
    
    def _get_mime_type(self, filename: str) -> str:
        """Get MIME type from filename extension"""
        ext = filename.lower().split('.')[-1]
        mime_types = {
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'png': 'image/png',
            'webp': 'image/webp',
            'mp4': 'video/mp4',
            'mov': 'video/quicktime',
            'avi': 'video/x-msvideo',
            'webm': 'video/webm',
            'mkv': 'video/x-matroska',
            'pdf': 'application/pdf',
            'doc': 'application/msword',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'txt': 'text/plain',
            'rtf': 'application/rtf',
        }
        return mime_types.get(ext, 'application/octet-stream')
