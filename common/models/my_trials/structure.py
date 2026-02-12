"""
Pydantic schemas for Module/Deliverable/Section/Workflow management
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# -------------------------------------------------------------------------
# Module Schemas
# -------------------------------------------------------------------------

class ModuleCreate(BaseModel):
    """Create a new module"""
    name: str = Field(..., min_length=1, max_length=200, description="Module name (e.g., 'Regulatory Documents')")
    description: Optional[str] = Field(None, description="Optional module description")
    sequence_order: Optional[int] = Field(None, description="Display order")


class ModuleUpdate(BaseModel):
    """Update module details"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    sequence_order: Optional[int] = None


class ModuleResponse(BaseModel):
    """Module response"""
    id: int
    trial_id: int
    name: str
    description: Optional[str]
    sequence_order: Optional[int]
    deliverable_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class ModuleListResponse(BaseModel):
    """List of modules"""
    modules: List[ModuleResponse]
    total: int


# -------------------------------------------------------------------------
# Deliverable Schemas
# -------------------------------------------------------------------------

class DeliverableCreate(BaseModel):
    """Create a new deliverable"""
    name: str = Field(..., min_length=1, max_length=200, description="Deliverable name (e.g., 'Protocol')")
    description: Optional[str] = Field(None, description="Optional deliverable description")
    sequence_order: Optional[int] = Field(None, description="Display order within module")


class DeliverableUpdate(BaseModel):
    """Update deliverable details"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    sequence_order: Optional[int] = None


class DeliverableResponse(BaseModel):
    """Deliverable response"""
    id: int
    trial_id: int
    module_id: int
    name: str
    description: Optional[str]
    sequence_order: Optional[int]
    section_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class DeliverableListResponse(BaseModel):
    """List of deliverables"""
    deliverables: List[DeliverableResponse]
    total: int


# -------------------------------------------------------------------------
# Section Schemas
# -------------------------------------------------------------------------

class SectionCreate(BaseModel):
    """Create a new section"""
    name: str = Field(..., min_length=1, max_length=200, description="Section name (e.g., 'Study Design')")
    description: Optional[str] = Field(None, description="Optional section description")
    sequence_order: Optional[int] = Field(None, description="Display order within deliverable")


class SectionUpdate(BaseModel):
    """Update section details"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    sequence_order: Optional[int] = None


class SectionResponse(BaseModel):
    """Section response"""
    id: int
    trial_id: int
    module_id: int
    deliverable_id: int
    name: str
    description: Optional[str]
    sequence_order: Optional[int]
    workflow_stage_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class SectionListResponse(BaseModel):
    """List of sections"""
    sections: List[SectionResponse]
    total: int


# -------------------------------------------------------------------------
# Workflow Stage Schemas
# -------------------------------------------------------------------------

class WorkflowStageCreate(BaseModel):
    """Create a new workflow stage"""
    name: str = Field(..., min_length=1, max_length=100, description="Stage name (e.g., 'Draft', 'Review')")
    sequence_order: int = Field(..., ge=1, description="Stage order in workflow (1, 2, 3...)")
    is_editable: bool = Field(True, description="Can content be edited in this stage?")
    description: Optional[str] = Field(None, description="Optional stage description")


class WorkflowStageUpdate(BaseModel):
    """Update workflow stage"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    sequence_order: Optional[int] = Field(None, ge=1)
    is_editable: Optional[bool] = None
    description: Optional[str] = None
    status: Optional[str] = Field(None, description="Stage status (e.g., 'pending', 'in_progress', 'completed')")


class WorkflowStageResponse(BaseModel):
    """Workflow stage response"""
    id: int
    section_id: int
    name: str
    sequence_order: int
    is_editable: bool
    status: Optional[str]
    description: Optional[str]
    assigned_member_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class WorkflowStageListResponse(BaseModel):
    """List of workflow stages"""
    stages: List[WorkflowStageResponse]
    total: int


# -------------------------------------------------------------------------
# Workflow Stage Member Schemas
# -------------------------------------------------------------------------

class WorkflowStageMemberAdd(BaseModel):
    """Assign user/team to workflow stage"""
    user_id: Optional[int] = Field(None, description="User ID to assign")
    team_id: Optional[int] = Field(None, description="Team ID to assign")
    org_id: Optional[int] = Field(None, description="Organization ID (required if user_id provided)")


class WorkflowStageMemberResponse(BaseModel):
    """Workflow stage member"""
    id: int
    stage_id: int
    user_id: Optional[int]
    team_id: Optional[int]
    org_id: Optional[int]
    assigned_at: datetime
    
    class Config:
        from_attributes = True


class WorkflowStageMemberListResponse(BaseModel):
    """List of stage members"""
    members: List[WorkflowStageMemberResponse]
    total: int
