from typing import Optional, Dict, Any, Generic, TypeVar, List, Union
from pydantic import BaseModel, Field, RootModel
from enum import Enum

# Define generic types
T = TypeVar('T')
K = TypeVar('K')  # For keyed collections

class ResponseStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"

class StandardResponse(BaseModel, Generic[T]):
    """
    Standard API response format used across all endpoints
    
    Attributes:
        status: Response status (success, error, warning)
        message: Human-readable message
        data: Optional response data of generic type T
    """
    status: ResponseStatus
    message: str
    data: Optional[T] = None

class PaginationRequest(BaseModel):
    """Pagination request parameters"""
    page        : int           = Field(0   , ge=0  , description="Page number (0-based indexing)")
    limit       : int           = Field(25  , gt=0  , description="Results per page")
    sort_by     : Optional[str] = Field(None        , description="Field to sort by")
    sort_dir    : Optional[str] = Field("asc"       , description="Sort direction (asc/desc)")

    model_config = {
        "json_schema_extra": {
            "example": {
                "page": 0,
                "limit": 25,
                "sort_by": "name",
                "sort_dir": "asc"
            }
        }
    }

class PaginationMeta(BaseModel):
    """Metadata for paginated responses"""
    total_items     : int   = Field(..., description="Total number of items across all pages")
    total_pages     : int   = Field(..., description="Total number of pages")
    current_page    : int   = Field(..., description="Current page number (0-based)")
    page_size       : int   = Field(..., description="Number of items per page")
    has_next        : bool  = Field(..., description="Whether there is a next page")
    has_previous    : bool  = Field(..., description="Whether there is a previous page")

    model_config = {
        "json_schema_extra": {
            "example": {
                "total_items": 100,
                "total_pages": 4,
                "current_page": 0,
                "page_size": 25,
                "has_next": True,
                "has_previous": False
            }
        }
    }

class ResourceCollection(BaseModel, Generic[T]):
    """List of resources without pagination metadata"""
    items: List[T] = Field(..., description="List of items")

# Using RootModel with the generic parameter directly
class KeyedResourceCollection(RootModel[Dict[K, List[T]]], Generic[T, K]):
    """Resource collection with domain-specific key"""
    # The RootModel[Dict[K, List[T]]] syntax is the correct way to parametrize RootModel in Pydantic v2

# Using a simpler approach - for immediate compatibility
class ResourceResponse(BaseModel):
    """Model for paginated resources with flexible structure"""
    # This will accept any resources structure while maintaining type hints for pagination
    resources: Dict[str, List[Any]] = Field(..., description="Resources by name")
    pagination: PaginationMeta = Field(..., description="Pagination metadata")

class PaginatedResponse(StandardResponse):
    """
    Paginated response format for list endpoints
    
    Attributes:
        status: Response status (success, error, warning)
        message: Human-readable message
        data: Object containing resources and pagination metadata
    """
    data: ResourceResponse

# Common error responses
class ValidationError(BaseModel):
    """
    Field validation error format
    """
    field: str
    message: str


class ErrorResponse(StandardResponse):
    """
    Standard error response with validation details
    """
    status: ResponseStatus = ResponseStatus.ERROR
    errors: Optional[List[ValidationError]] = None


# Authentication related models
class TokenResponse(StandardResponse):
    """
    Authentication token response
    """
    data: Dict[str, Any] = {
        "access_token": str,
        "token_type": str,
        "expires_at": int
    }