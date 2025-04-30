from typing import Optional, Dict, Any, Generic, TypeVar, List
from pydantic import BaseModel, Field
from enum import Enum

# Define a generic type for the data field
T = TypeVar('T')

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
    page        : int           = Field(0   , ge=0  , description="Page number")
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


class PaginatedResponse(StandardResponse, Generic[T]):
    """
    Paginated response format for list endpoints
    
    Attributes:
        total: Total number of records
        page: Current page number
        page_size: Number of records per page
        results: List of records for the current page
    """
    data: Dict[str, Any] = {
        "total": 0,
        "page": 0,
        "limit": 25,
        "results": List[T]
    }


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