from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from datetime import datetime

from common.models.protocol.section_models import SectionContent
# ------------------------------------------------
# Form Models
# ------------------------------------------------

class EnterSectionChatForm(BaseModel):
    """Form for entering a section chat"""
    
    user_id: int
    active_org_id: int
    protocol_id: int  
    section_id: int
    message_limit: Optional[int] = 50
    force_new: Optional[bool] = False  # If True, always create a new conversation
    title: Optional[str] = None  # Custom title for new conversations


class GetConversationsForSectionForm(BaseModel):
    """Form for getting all conversations for a section"""
    
    user_id: int
    protocol_id: int
    section_id: int


class GetConversationHistoryForm(BaseModel):
    """Form for getting conversation history with timestamp-based pagination"""
    user_id: int
    protocol_id: int
    conversation_id: int
    limit: Optional[int] = 50  # Number of messages to fetch
    before_timestamp: Optional[str] = None  # ISO format timestamp for pagination
    include_metadata: Optional[bool] = True  # Whether to include agent state info


class SendMessageForm(BaseModel):
    """Form for sending a message"""
    
    protocol_id: int  # Added back for simplicity
    conversation_id: int
    message: str
    user_id: Optional[int] = None
    additional_metadata: Optional[Dict[str, Any]] = {}
    # Removed: model_id, section_id, section_type (still derived from conversation)


class LoadMoreMessagesForm(BaseModel):
    """Form for loading more messages in a conversation"""
    protocol_id: int
    conversation_id: int
    before_timestamp: str  # ISO format timestamp - get messages before this time
    limit: Optional[int] = 50

    user_id         : Optional[int] = None


class EnterResearchAgentChatForm(BaseModel):
    """Form for entering a research agent chat"""
    protocol_id: int
    message_limit: Optional[int] = 50
    force_new: Optional[bool] = False  # If True, always create a new conversation
    title: Optional[str] = None  # Custom title for new conversations

    user_id         : Optional[int] = None
    active_org_id   : Optional[int] = None

class GetResearchAgentConversationsForm(BaseModel):
    """Form for getting all conversations for a protocol - research agent"""

    protocol_id: int

    user_id         : Optional[int] = None

# ------------------------------------------------
# Response Models
# ------------------------------------------------

class ConversationResponse(BaseModel):
    message                     : str = Field(description="Main response content in markdown format")
    section_data                : Optional[SectionContent] = Field(default=None, description="Structured section data when available")
    questions_for_user          : List[str] = Field(default_factory=list, description="List of questions the agent has for the user")
    suggestions                 : List[str] = Field(default_factory=list, description="List of suggestions the agent has for the user")
    should_finalize             : bool = Field(default=False, description="Whether the conversation should be finalized")
    finalization_triggered      : bool = Field(default=False, description="Whether finalization has been triggered")
    completeness_info           : Dict[str, Any] = Field(default_factory=dict, description="Information about the completeness of the conversation")
    knowledge_items_referenced  : List[str] = Field(default_factory=list, description="List of knowledge items referenced in the conversation")



class ConversationSummaryResponse(BaseModel):
    summary_type: str
    content: str
    key_topics: List[str]
    important_facts: List[str]
    user_preferences: Dict[str, Any]


class ConversationHistoryResponse(BaseModel):
    """Response model for conversation history with pagination info"""
    conversation_id: int
    agent_id: int
    section_id: int
    status: str
    title: str
    messages: List[Dict[str, Any]]
    has_more_messages: bool  # Whether there are more messages to load
    total_message_count: Optional[int] = None
    oldest_timestamp: Optional[str] = None  # ISO timestamp of oldest message in this batch
    newest_timestamp: Optional[str] = None  # ISO timestamp of newest message in this batch
    gathered_information: Dict[str, Any] = {}
    missing_elements: Dict[str, Any] = {}
    completeness_score: int = 0
    ready_for_finalization: bool = False


class MessagesResponse(BaseModel):
    """Response model for paginated messages only"""
    conversation_id: int
    messages: List[Dict[str, Any]]
    has_more_messages: bool
    oldest_timestamp: Optional[str] = None  # ISO timestamp of oldest message
    newest_timestamp: Optional[str] = None  # ISO timestamp of newest message
    total_loaded: int


class ProtocolGenerationResponse(BaseModel):
    """Response model for protocol generation results"""
    content: str = Field(description="Main response content in markdown format")
    document_type: str  # e.g., "clinical_protocol", "complete_protocol"
    sections_integrated: List[str]  # List of section names that were integrated
    protocol_metadata: Dict[str, Any]  # Protocol ID, title, version, generation date, etc.
    validation_results: Dict[str, Any]  # Validation scores, issues, warnings, recommendations