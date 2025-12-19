"""
Shared Pydantic models for Pipeline operations.
These models are used across multiple pipeline handlers and features.
"""
from typing import List, Literal, Optional, Union
from pydantic import BaseModel, Field


__all__ = [
    'PipelineParameterForm',
    'StageDefinitionForm',
    'ResourceConfig',
    'UpdatePipelineParameterForm',
    'ParameterValueForm',
]


class PipelineParameterForm(BaseModel):
    """Form for defining pipeline parameters"""
    id: Optional[int] = None
    name: Union[str, int, float]
    description: Optional[str] = None
    param_type: Literal['text', 'number', 'select', 'organization']
    default: str
    choices: Optional[List[str]] = None
    stages: Optional[List[int]] = []


class StageDefinitionForm(BaseModel):
    """Form for defining pipeline stages"""
    stage_id: str = Field(..., min_length=2, max_length=255)
    stage_name: str = Field(..., min_length=2, max_length=255)
    stage_description: Optional[str] = None
    display_order: Optional[int] = None
    stage_run_config: dict = Field(...)
    parameters: Optional[List[PipelineParameterForm]] = []


class ResourceConfig(BaseModel):
    """Resource configuration for pipeline execution"""
    cpu: int
    memory: int


class UpdatePipelineParameterForm(BaseModel):
    """Form for updating pipeline parameters"""
    parameters: List[PipelineParameterForm]


class ParameterValueForm(BaseModel):
    """Form for providing parameter values when starting/rerunning pipelines"""
    parameter_id: int
    parameter_value: Union[str, int]
