from typing import List, Dict, Any, TypeVar, Optional
from math import ceil
from common.models.api_models import StandardResponse, ResponseStatus, PaginationMeta, ResourceResponse, PaginatedResponse

T = TypeVar('T')

def create_paginated_response(
    items: List[Any],
    total_items: int,
    page: int,
    limit: int,
    resource_name: str,
    message: str = "Items retrieved successfully"
) -> StandardResponse:
    """
    Create a standardized paginated response with domain-specific resource naming
    
    Args:
        items: List of items for the current page
        total_items: Total number of items across all pages
        page: Current page number (0-based)
        limit: Number of items per page
        resource_name: Domain-specific name for the resource collection (e.g., "users", "organizations")
        message: Response message
    
    Returns:
        StandardResponse with items wrapped in the resource name and pagination metadata
    """
    # Calculate pagination metadata
    total_pages = ceil(total_items / limit) if total_items > 0 else 1
    has_next = page < total_pages - 1
    has_previous = page > 0
    
    # Create pagination metadata
    pagination = PaginationMeta(
        total_items=total_items,
        total_pages=total_pages,
        current_page=page,
        page_size=limit,
        has_next=has_next,
        has_previous=has_previous
    )
    
    # Create paginated collection
    resources_data = ResourceResponse(
        resources={resource_name: items},
        pagination=pagination
    )
    
    # Return standard response
    return StandardResponse(
        status=ResponseStatus.SUCCESS,
        message=message,
        data=resources_data
    )