"""
Form data parsing utilities for media and social content.

Provides common functions for parsing multipart/form-data requests
with nested structures and media arrays. Eliminates duplication across
endpoints that handle file uploads and complex form data.

USAGE:
    from common.media.parsers import parse_tags_from_form, parse_media_array_from_form
    
    # Parse tags
    tags = parse_tags_from_form(form_data.get("tags"))
    
    # Parse media array
    media_list = parse_media_array_from_form(form_data, "media", MediaCreateRequest)
"""
import json
import logging
from typing import Optional, List, Type, Set
from fastapi import UploadFile
from pydantic import BaseModel

logger = logging.getLogger(__name__)


def parse_tags_from_form(tags_str: Optional[str]) -> Optional[List[str]]:
    """
    Parse tags from form data as JSON array format.
    
    Args:
        tags_str: JSON string array from form data (can be None)
        
    Returns:
        List of tag strings, or None if no valid tags found
        
    Examples:
        parse_tags_from_form('["tag1", "tag2"]')  # JSON array
        → ["tag1", "tag2"]
        
        parse_tags_from_form('["oncology"]')  # Single tag
        → ["oncology"]
        
        parse_tags_from_form(None)
        → None
    """
    if not tags_str:
        return None
    
    try:
        # Parse as JSON array
        tags = json.loads(tags_str)
        if isinstance(tags, list):
            # Filter out empty strings and strip whitespace
            return [str(tag).strip() for tag in tags if str(tag).strip()]
        else:
            return None
    except (json.JSONDecodeError, TypeError):
        return None


def parse_id_list_from_form(ids_str: Optional[str]) -> Optional[List[int]]:
    """
    Parse integer ID list from form data as JSON array format.
    
    Args:
        ids_str: JSON string array from form data (can be None)
        
    Returns:
        List of integer IDs, or None if no valid IDs found
        
    Examples:
        parse_id_list_from_form('[1, 2, 3]')  # JSON array
        → [1, 2, 3]
        
        parse_id_list_from_form('[1]')  # Single ID
        → [1]
        
        parse_id_list_from_form('[1, "invalid", 3]')  # Skips invalid values
        → [1, 3]
    """
    if not ids_str:
        return None
    
    try:
        # Parse as JSON array
        parsed = json.loads(ids_str)
        if isinstance(parsed, list):
            # Convert to integers, skip invalid values
            id_list = []
            for item in parsed:
                try:
                    if isinstance(item, (int, str)) and str(item).strip().isdigit():
                        id_list.append(int(item))
                except (ValueError, TypeError):
                    continue
            return id_list if id_list else None
        else:
            return None
    except (json.JSONDecodeError, TypeError):
        return None


def parse_media_array_from_form(
    form_data,
    prefix: str = "media",
    media_request_class: Type[BaseModel] = None
) -> Optional[List[dict]]:
    """
    Parse nested media array from multipart/form-data.
    
    Handles patterns like:
        media[0][file], media[0][media_type], media[0][alt_text], media[0][media_order]
        media[1][file], media[1][media_type], ...
    
    Args:
        form_data: FastAPI form data object
        prefix: Field prefix (e.g., "media", "add_media")
        media_request_class: Optional Pydantic model class to instantiate.
                           If None, returns list of dicts with raw data.
        
    Returns:
        List of media items (Pydantic models or dicts), or None if no media found.
        Only includes items that have both file and media_type.
        
    Examples:
        # In route handler:
        form_data = await request.form()
        media_list = parse_media_array_from_form(form_data, "media", MediaCreateRequest)
        
        # Frontend form encoding:
        <input name="media[0][file]" type="file" />
        <input name="media[0][media_type]" value="image" />
        <input name="media[0][alt_text]" value="Description" />
        <input name="media[0][media_order]" value="0" />
    """
    # Find all keys that start with the prefix
    media_keys = [key for key in form_data.keys() if key.startswith(f"{prefix}[")]
    
    if not media_keys:
        return None
    
    # Extract unique media indices from keys like "prefix[N][field]"
    media_indices: Set[int] = set()
    for key in media_keys:
        try:
            # Extract index from "prefix[N][field]"
            parts = key.split("[")
            if len(parts) >= 2:
                index_str = parts[1].rstrip("]")
                media_index = int(index_str)
                media_indices.add(media_index)
        except (ValueError, IndexError):
            continue
    
    if not media_indices:
        return None
    
    # Process each media index in sorted order
    media_list = []
    
    for media_index in sorted(media_indices):
        # Get file (required)
        file_key = f"{prefix}[{media_index}][file]"
        file = form_data.get(file_key)
        
        # Get media_type (required)
        media_type_key = f"{prefix}[{media_index}][media_type]"
        media_type = form_data.get(media_type_key)
        
        # Skip if missing required fields
        if not media_type:
            continue
        
        # Only include items that have actual files
        if not (file and hasattr(file, 'filename')):
            continue
        
        # Get optional fields
        alt_text_key = f"{prefix}[{media_index}][alt_text]"
        media_order_key = f"{prefix}[{media_index}][media_order]"
        
        alt_text = form_data.get(alt_text_key)
        
        # Parse media_order (default to media_index if not provided)
        media_order = media_index
        media_order_str = form_data.get(media_order_key)
        if media_order_str:
            try:
                media_order = int(media_order_str)
            except (ValueError, TypeError):
                media_order = media_index
        
        # Build media item
        media_data = {
            "file": file,
            "media_type": media_type,
            "alt_text": alt_text,
            "media_order": media_order
        }
        
        # Instantiate Pydantic model if class provided
        if media_request_class:
            try:
                media_item = media_request_class(**media_data)
                media_list.append(media_item)
            except Exception as e:
                logger.warning(f"Failed to instantiate {media_request_class.__name__}: {e}")
                continue
        else:
            # Return raw dict
            media_list.append(media_data)
    
    return media_list if media_list else None


def parse_int_from_form(value: Optional[str], default: Optional[int] = None) -> Optional[int]:
    """
    Parse integer from form data string.
    
    Args:
        value: String value from form data
        default: Default value if parsing fails
        
    Returns:
        Parsed integer or default value
    """
    if not value:
        return default
    
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def parse_enum_from_form(value: Optional[str], enum_class, default):
    """
    Parse enum value from form data string.
    
    Args:
        value: String value from form data
        enum_class: Enum class to parse into
        default: Default enum value if parsing fails
        
    Returns:
        Enum value or default
        
    Example:
        visibility = parse_enum_from_form(
            form_data.get("visibility"),
            VisibilityType,
            VisibilityType.PUBLIC
        )
    """
    if not value:
        return default
    
    try:
        return enum_class(value)
    except (ValueError, TypeError):
        return default
