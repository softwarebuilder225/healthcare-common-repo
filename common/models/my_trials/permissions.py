"""
Pydantic schemas for Permission Management

Used by team and user permission APIs
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from common.sqlalchemy_models.my_trials._main.enum import AccessLevel


# -------------------------------------------------------------------------
# Team Schemas
# -------------------------------------------------------------------------

class TeamCreate(BaseModel):
    """Create a new team"""
    name: str = Field(..., min_length=1, max_length=200, description="Team name (e.g., 'Protocol Writers')")
    description: Optional[str] = Field(None, description="Optional team description")


class TeamUpdate(BaseModel):
    """Update team details"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None


class TeamMemberResponse(BaseModel):
    """Team member info"""
    user_id: int
    org_id: int
    added_at: datetime
    
    class Config:
        from_attributes = True


class TeamResponse(BaseModel):
    """Team details response"""
    id: int
    trial_id: int
    name: str
    description: Optional[str]
    member_count: int
    user_is_member: bool = False
    members: Optional[List[TeamMemberResponse]] = None
    created_by_user_id: Optional[int]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class TeamListResponse(BaseModel):
    """List of teams"""
    teams: List[TeamResponse]
    total: int


# -------------------------------------------------------------------------
# Team Member Schemas
# -------------------------------------------------------------------------

class TeamMemberAdd(BaseModel):
    """Add member to team"""
    user_id: int = Field(..., description="User ID to add")
    org_id: int = Field(..., description="Organization ID the user represents")


# -------------------------------------------------------------------------
# Permission Schemas (shared by team and user permission APIs)
# -------------------------------------------------------------------------

class TeamPermissionGrant(BaseModel):
    """Grant permission to team"""
    resource_type: str = Field(
        ..., 
        description="Type of resource: 'trial', 'module', 'deliverable', 'section'"
    )
    resource_id: Optional[int] = Field(
        None, 
        description="Resource ID (not needed for trial-level)"
    )
    module_id: Optional[int] = Field(
        None, 
        description="Module ID (needed for deliverable/section level)"
    )
    deliverable_id: Optional[int] = Field(
        None, 
        description="Deliverable ID (needed for section level)"
    )
    access_level: AccessLevel = Field(..., description="Permission level to grant")
    notes: Optional[str] = Field(None, description="Optional notes about this permission")


class TeamPermissionResponse(BaseModel):
    """Permission grant response"""
    team_id: int
    resource_type: str
    resource_id: Optional[int]
    access_level: AccessLevel
    granted_at: datetime
    
    class Config:
        from_attributes = True
        use_enum_values = True


class UserPermissionGrant(BaseModel):
    """Grant permission to user (same structure as team permissions)"""
    resource_type: str = Field(
        ..., 
        description="Type of resource: 'trial', 'module', 'deliverable', 'section'"
    )
    resource_id: Optional[int] = Field(
        None, 
        description="Resource ID (not needed for trial-level)"
    )
    module_id: Optional[int] = Field(
        None, 
        description="Module ID (needed for deliverable/section level)"
    )
    deliverable_id: Optional[int] = Field(
        None, 
        description="Deliverable ID (needed for section level)"
    )
    user_id: int = Field(..., description="User ID to grant permission to")
    org_id: int = Field(..., description="Organization ID the user represents")
    access_level: AccessLevel = Field(..., description="Permission level to grant")
    notes: Optional[str] = Field(None, description="Optional notes about this permission")


class UserPermissionResponse(BaseModel):
    """User permission grant response"""
    user_id: int
    org_id: int
    resource_type: str
    resource_id: Optional[int]
    access_level: AccessLevel
    granted_at: datetime
    
    class Config:
        from_attributes = True
        use_enum_values = True
