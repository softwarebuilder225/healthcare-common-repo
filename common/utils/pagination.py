from typing import List, Dict, Any, TypeVar, Optional
from math import ceil


def get_pagination_dict(
    total_count: int,
    page: int,
    limit: int
) -> Dict[str, Any]:
    """
    Calculate pagination metadata and return a clean dictionary
    
    Args:
        total_count: Total number of items
        page: Current page (0-based)
        limit: Items per page
        
    Returns:
        Dictionary with pagination metadata
    """
    total_pages = ceil(total_count / limit) if total_count > 0 else 1
    has_next = page < total_pages - 1
    has_previous = page > 0
    
    return {
        "total_items"   : total_count,
        "total_pages"   : total_pages,
        "current_page"  : page,
        "page_size"     : limit,
        "has_next"      : has_next,
        "has_previous"  : has_previous
    }