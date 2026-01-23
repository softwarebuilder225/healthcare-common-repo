"""
QR code generation and upload utilities for profile QR codes
"""
import io
import logging
import qrcode
from typing import Optional
from PIL import Image

from common.utils.config_settings import get_settings
from .storage import S3MediaStorage

logger = logging.getLogger(__name__)
settings = get_settings()


def generate_profile_url(profile_type: str, profile_id: str) -> str:
    """
    Generate the profile URL for QR code based on environment
    
    Args:
        profile_type: Either 'org' or 'site'
        profile_id: The org_uq_id or kitsa_id
        
    Returns:
        Full URL to the profile page
    """
    # Use FRONTEND_URL from settings (automatically set based on STAGE and RUN_LOCAL)
    base_url = settings.FRONTEND_URL.replace("http://", "https://")  # Ensure https for QR codes
    
    # Build the URL path
    if profile_type == "org":
        return f"{base_url}/qro/{profile_id}"
    elif profile_type == "site":
        return f"{base_url}/qrs/{profile_id}"
    else:
        raise ValueError(f"Invalid profile_type: {profile_type}. Must be 'org' or 'site'")


def generate_qr_code_image(url: str, size: int = 1024) -> bytes:
    """
    Generate high-quality QR code image as bytes
    
    Args:
        url: The URL to encode in the QR code
        size: Size of the QR code image (width and height in pixels). Default 1024 for high quality.
        
    Returns:
        QR code image as bytes in PNG format
    """
    # Create QR code with automatic version detection and high error correction
    qr = qrcode.QRCode(
        version=None,  # Auto-determine based on data length
        error_correction=qrcode.constants.ERROR_CORRECT_H,  # 30% error correction (highest)
        box_size=20,  # Pixels per module (higher = better quality)
        border=4,  # 4 modules border (QR code spec minimum)
    )
    qr.add_data(url)
    qr.make(fit=True)
    
    # Create high-resolution image
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert PIL Image to RGB mode if needed (QR code creates '1' mode)
    if img.mode != 'RGB':
        img = img.convert('RGB')
    
    # Resize to exact target size using high-quality LANCZOS resampling
    img = img.resize((size, size), Image.Resampling.LANCZOS)
    
    # Convert to bytes with PNG format for lossless quality
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG', optimize=True)
    img_byte_arr.seek(0)
    
    return img_byte_arr.getvalue()


def upload_qr_code_to_s3(qr_image_bytes: bytes, s3_key: str, access_level: str = "public") -> str:
    """
    Upload QR code image to S3 datastore bucket
    
    Args:
        qr_image_bytes: QR code image as bytes
        s3_key: S3 key without prefix (e.g., "qr_codes/org/ko-12345678.png")
        access_level: Access level for S3 path ("public" or "private")
        
    Returns:
        CloudFront path of the uploaded file (e.g., "public/qr_codes/org/ko-12345678.png")
    """
    try:
        # Build full S3 key with access level prefix
        full_s3_key = f"{access_level}/{s3_key}"
        
        # Use S3MediaStorage for consistent upload handling
        storage = S3MediaStorage()
        
        success = storage.upload(
            file_data=qr_image_bytes,
            s3_key=full_s3_key,
            content_type='image/png',
            metadata={
                'Cache-Control': 'public, max-age=31536000'  # Cache for 1 year
            }
        )
        
        if not success:
            raise Exception("S3 upload failed")
        
        logger.info(f"QR code uploaded to S3: {full_s3_key}")
        return full_s3_key
        
    except Exception as e:
        logger.error(f"Failed to upload QR code to S3: {str(e)}")
        raise


def generate_and_upload_qr_code(profile_type: str, profile_id: str, access_level: str = "public") -> str:
    """
    Generate QR code for a profile and upload to S3
    
    Args:
        profile_type: Either 'org' or 'site'
        profile_id: The org_uq_id or kitsa_id
        access_level: Access level for S3 path ("public" or "private"), default "public"
        
    Returns:
        CloudFront URL of the uploaded QR code
    """
    # Generate profile URL
    profile_url = generate_profile_url(profile_type, profile_id)
    
    # Generate QR code image
    qr_image_bytes = generate_qr_code_image(profile_url)
    
    # Generate S3 key (without prefix)
    s3_key = f"qr_codes/{profile_type}/{profile_id}.png"
    
    # Upload to S3
    cloudfront_path = upload_qr_code_to_s3(qr_image_bytes, s3_key, access_level)
    
    # Convert S3 key to CloudFront URL
    cloudfront_url = settings.s3_key_to_datastore_url(cloudfront_path)
    
    logger.info(f"QR code generated and uploaded for {profile_type}/{profile_id}: {cloudfront_url}")
    return cloudfront_url


async def generate_qr_code(profile_type: str, profile_id: str, access_level: str = "public") -> str:
    """
    Generate QR code for a profile and upload to S3
    
    Args:
        profile_type: Either 'org' or 'site'
        profile_id: The org_uq_id or kitsa_id
        access_level: Access level for S3 path ("public" or "private"), default "public"
        
    Returns:
        CloudFront URL of the QR code
    """
    logger.info(f"Generating new QR code for {profile_type}/{profile_id}")
    qr_url = generate_and_upload_qr_code(profile_type, profile_id, access_level)
    return qr_url


if __name__ == "__main__":
    # Test the QR code generation
    import asyncio
    
    async def test():
        # Test organization QR code
        org_qr_url = await generate_qr_code("org", "ko-12345678")
        print(f"Org QR Code URL: {org_qr_url}")
        
        # Test site QR code
        site_qr_url = await generate_qr_code("site", "ks-87654321")
        print(f"Site QR Code URL: {site_qr_url}")
    
    asyncio.run(test())
