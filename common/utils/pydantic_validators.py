"""
Reusable Pydantic field validators for consistent input normalization across all APIs.

Usage:
    from common.utils.pydantic_validators import strip_optional_string, clean_string_list
    from pydantic import field_validator
    
    class MyForm(BaseModel):
        search: Optional[str] = None
        tags: Optional[List[str]] = None
        
        _normalize_search = field_validator("search")(strip_optional_string)
        _normalize_tags = field_validator("tags")(clean_string_list)
"""
from typing import List, Optional


def strip_optional_string(v: Optional[str]) -> Optional[str]:
    """
    Strip whitespace from optional string fields and convert empty strings to None.
    
    Examples:
        "  hello  " -> "hello"
        "   " -> None
        None -> None
    """
    if v is None:
        return None
    v = v.strip()
    return v or None


def strip_required_string(v: Optional[str]) -> str:
    """
    Strip whitespace from required string fields.
    Raises ValueError if the result is empty.
    
    Examples:
        "  hello  " -> "hello"
        "   " -> ValueError
        None -> ValueError
    """
    if v is None:
        raise ValueError("Value cannot be None")
    v = v.strip()
    if not v:
        raise ValueError("Value cannot be empty")
    return v


def clean_string_list(v: Optional[List[str]]) -> Optional[List[str]]:
    """
    Strip whitespace from list items, remove empty items, and convert empty lists to None.
    
    Examples:
        ["tag1", "  ", "tag2"] -> ["tag1", "tag2"]
        [] -> None
        None -> None
    """
    if v is None:
        return None
    clean = [item.strip() for item in v if item and item.strip()]
    return clean or None


def deduplicate_string_list(v: Optional[List[str]], case_insensitive: bool = True) -> Optional[List[str]]:
    """
    Remove duplicates from string list while preserving order.
    
    Args:
        v: List of strings to deduplicate
        case_insensitive: If True, treats "Tag" and "tag" as duplicates
    
    Examples:
        ["tag1", "Tag1", "tag2"] -> ["tag1", "tag2"] (case_insensitive=True)
        ["tag1", "Tag1", "tag2"] -> ["tag1", "Tag1", "tag2"] (case_insensitive=False)
    """
    if v is None:
        return None
    
    seen = set()
    result = []
    for item in v:
        key = item.lower() if case_insensitive else item
        if key not in seen:
            seen.add(key)
            result.append(item)
    
    return result or None


def normalize_string_lower(v: Optional[str]) -> Optional[str]:
    """
    Normalize string to lowercase after stripping whitespace.
    
    Examples:
        "  Hello World  " -> "hello world"
        None -> None
    """
    if v is None:
        return None
    v = v.strip()
    if not v:
        return None
    return v.lower()
