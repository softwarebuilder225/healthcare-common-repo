"""
Media processing utilities for images and videos.
"""
import logging
import io
import tempfile
import os
from dataclasses import dataclass
from typing import Tuple, Optional
from fastapi import HTTPException, status
from PIL import Image, ImageOps
import ffmpeg

logger = logging.getLogger(__name__)


@dataclass
class MediaVariant:
    """Configuration for a media variant (original, thumbnail, medium, etc.)"""
    name: str
    size: Tuple[int, int]
    quality: int = 85
    fit_to_canvas: bool = False  # Pad to exact size (True for square profile/thumbnail outputs)


def process_image(
    image_data: bytes,
    size: Tuple[int, int],
    quality: int = 85,
    format: str = "WebP",
    fit_to_canvas: bool = False
) -> bytes:
    """
    Process image: resize, optimize, convert format.
    
    Args:
        image_data: Raw image bytes
        size: Target size tuple (width, height) — used as the max bounding box for resizing
        quality: Image quality (1-100)
        format: Output format (WebP, JPEG, PNG)
        fit_to_canvas: When True, pads the resized image onto an exact `size` canvas
                       (useful for square profile/thumbnail outputs). When False (default),
                       saves the image at its natural aspect-ratio-preserved dimensions
                       so no white borders are added (suitable for gallery/social images).
        
    Returns:
        Processed image bytes
        
    Raises:
        HTTPException: If image processing fails
    """
    try:
        # Open image
        image = Image.open(io.BytesIO(image_data))
        
        # Handle EXIF orientation
        image = ImageOps.exif_transpose(image)
        
        # Convert to RGB if necessary
        if image.mode in ("RGBA", "P"):
            image = image.convert("RGB")
        
        # Resize maintaining aspect ratio within the bounding box
        image.thumbnail(size, Image.Resampling.LANCZOS)
        
        if fit_to_canvas:
            # Pad onto an exact-size canvas (e.g. square profile pictures)
            canvas = Image.new("RGB", size, (255, 255, 255))
            x = (size[0] - image.size[0]) // 2
            y = (size[1] - image.size[1]) // 2
            canvas.paste(image, (x, y))
            output_image = canvas
        else:
            # Save at natural dimensions — no white padding added
            output_image = image
        
        # Save with specified format
        output_buffer = io.BytesIO()
        output_image.save(output_buffer, format=format, quality=quality, optimize=True)
        
        return output_buffer.getvalue()
        
    except Exception as e:
        logger.error(f"Error processing image: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file or processing error"
        )


def process_video(
    video_data: bytes,
    size: Tuple[int, int],
    quality: int = 85,
    codec: str = "h264"
) -> bytes:
    """
    Process video: compress, transcode, resize.
    
    Args:
        video_data: Raw video bytes
        size: Target resolution tuple (width, height) - e.g., (1920, 1080), (1280, 720), (640, 480)
        quality: Video quality/bitrate indicator (1-100) - maps to CRF value
        codec: Target codec (h264, h265, vp9, etc.)
        
    Returns:
        Processed video bytes
        
    Raises:
        HTTPException: If video processing fails
    """
    try:
        # Create temporary files for input and output
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_input:
            temp_input.write(video_data)
            temp_input_path = temp_input.name
        
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_output:
            temp_output_path = temp_output.name
        
        try:
            # Map quality (1-100) to CRF value (0-51, lower is better)
            # Quality 100 -> CRF 18 (high quality)
            # Quality 85 -> CRF 23 (default good quality)
            # Quality 50 -> CRF 28 (medium quality)
            # Quality 1 -> CRF 40 (low quality)
            crf = int(51 - (quality / 100) * 33)
            
            # Get input video info
            probe = ffmpeg.probe(temp_input_path)
            video_info = next(s for s in probe['streams'] if s['codec_type'] == 'video')
            input_width = int(video_info['width'])
            input_height = int(video_info['height'])
            
            # Calculate output dimensions maintaining aspect ratio
            target_width, target_height = size
            aspect_ratio = input_width / input_height
            
            if input_width > target_width or input_height > target_height:
                # Need to scale down
                if aspect_ratio > (target_width / target_height):
                    # Width is the limiting factor
                    output_width = target_width
                    output_height = int(target_width / aspect_ratio)
                else:
                    # Height is the limiting factor
                    output_height = target_height
                    output_width = int(target_height * aspect_ratio)
                
                # Ensure dimensions are even (required by h264)
                output_width = output_width if output_width % 2 == 0 else output_width - 1
                output_height = output_height if output_height % 2 == 0 else output_height - 1
            else:
                # Don't upscale, use original dimensions
                output_width = input_width
                output_height = input_height
            
            # Build ffmpeg command
            stream = ffmpeg.input(temp_input_path)
            
            # Video processing options
            video_options = {
                'vcodec': 'libx264' if codec == 'h264' else codec,
                'crf': crf,
                'preset': 'medium',  # Balance between speed and compression
                'movflags': '+faststart',  # Enable streaming
            }
            
            # Audio options - copy if exists, don't process
            audio_options = {
                'acodec': 'aac',
                'audio_bitrate': '128k'
            }
            
            # Apply scaling if needed
            if output_width != input_width or output_height != input_height:
                stream = stream.filter('scale', output_width, output_height)
            
            # Output
            stream = ffmpeg.output(
                stream,
                temp_output_path,
                **video_options,
                **audio_options
            )
            
            # Run ffmpeg
            ffmpeg.run(stream, overwrite_output=True, capture_stdout=True, capture_stderr=True)
            
            # Read processed video
            with open(temp_output_path, 'rb') as f:
                processed_data = f.read()
            
            logger.info(
                f"Video processed: {input_width}x{input_height} -> {output_width}x{output_height}, "
                f"quality={quality} (CRF={crf}), size={len(video_data)} -> {len(processed_data)} bytes"
            )
            
            return processed_data
            
        finally:
            # Cleanup temp files
            if os.path.exists(temp_input_path):
                os.unlink(temp_input_path)
            if os.path.exists(temp_output_path):
                os.unlink(temp_output_path)
    
    except ffmpeg.Error as e:
        logger.error(f"FFmpeg error processing video: {e.stderr.decode() if e.stderr else str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid video file or processing error"
        )
    except Exception as e:
        logger.error(f"Error processing video: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Video processing failed"
        )


def process_video_thumbnail(video_data: bytes, size: Tuple[int, int] = (640, 480), timestamp: float = 1.0) -> bytes:
    """
    Extract and process thumbnail from video.
    
    Args:
        video_data: Raw video bytes
        size: Thumbnail size
        timestamp: Time in seconds to extract frame from (default: 1 second)
        
    Returns:
        Thumbnail image bytes (WebP format)
        
    Raises:
        HTTPException: If thumbnail extraction fails
    """
    try:
        # Create temporary files
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_input:
            temp_input.write(video_data)
            temp_input_path = temp_input.name
        
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as temp_output:
            temp_output_path = temp_output.name
        
        try:
            # Extract frame at specified timestamp
            stream = ffmpeg.input(temp_input_path, ss=timestamp)
            stream = ffmpeg.filter(stream, 'scale', size[0], size[1], force_original_aspect_ratio='decrease')
            stream = ffmpeg.output(stream, temp_output_path, vframes=1, format='image2', vcodec='mjpeg')
            ffmpeg.run(stream, overwrite_output=True, capture_stdout=True, capture_stderr=True, quiet=True)
            
            # Read extracted frame
            with open(temp_output_path, 'rb') as f:
                frame_data = f.read()
            
            # Process through image processor for optimization and WebP conversion
            thumbnail_data = process_image(frame_data, size, quality=80, format="WebP")
            
            logger.info(f"Video thumbnail extracted at {timestamp}s, size: {len(thumbnail_data)} bytes")
            return thumbnail_data
            
        finally:
            # Cleanup temp files
            if os.path.exists(temp_input_path):
                os.unlink(temp_input_path)
            if os.path.exists(temp_output_path):
                os.unlink(temp_output_path)
    
    except ffmpeg.Error as e:
        logger.error(f"FFmpeg error extracting thumbnail: {e.stderr.decode() if e.stderr else str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to extract video thumbnail"
        )
    except Exception as e:
        logger.error(f"Error extracting video thumbnail: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Thumbnail extraction failed"
        )
