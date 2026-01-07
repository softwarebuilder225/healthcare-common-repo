from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from datetime import datetime
from enum import Enum


# ------------------------------------------------
# Form Models
# ------------------------------------------------

class EnterChatForm(BaseModel):
    """Form for entering any chat (content section, KB, general, etc.)"""
    
    user_id: int
    active_org_id: int
    deliverable_id: int
    section_id: int
    message_limit: Optional[int] = 50
    force_new: Optional[bool] = False  # If True, always create a new conversation
    title: Optional[str] = None  # Custom title for new conversations


class GetConversationsForm(BaseModel):
    """Form for getting all conversations for a section"""
    
    user_id: int
    deliverable_id: int
    section_id: int


class GetConversationHistoryForm(BaseModel):
    """Form for getting conversation history with timestamp-based pagination"""
    user_id: int
    deliverable_id: int
    conversation_id: int
    limit: Optional[int] = 50  # Number of messages to fetch
    before_timestamp: Optional[str] = None  # ISO format timestamp for pagination
    include_metadata: Optional[bool] = True  # Whether to include agent state info


class SendMessageForm(BaseModel):
    """Form for sending a message"""
    
    deliverable_id: int  # Added back for simplicity
    conversation_id: int
    message: str
    user_id: Optional[int] = None
    active_org_id: Optional[int] = None  # For WebSocket multi-tab streaming
    additional_metadata: Optional[Dict[str, Any]] = {}
    # Removed: model_id, section_id, section_type (still derived from conversation)


class LoadMoreMessagesForm(BaseModel):
    """Form for loading more messages in a conversation"""
    deliverable_id: int
    conversation_id: int
    before_timestamp: str  # ISO format timestamp - get messages before this time
    limit: Optional[int] = 50

    user_id         : Optional[int] = None


class DeleteConversationForm(BaseModel):
    """Form for deleting a conversation"""
    
    user_id: int
    deliverable_id: int
    conversation_id: int

# ------------------------------------------------
# Response Models
# ------------------------------------------------

class ConversationResponse(BaseModel):
    message                     : str = Field(description="Main response content in markdown format")
    
    follow_up_questions: List[str] = Field(
        default_factory=list, 
        description="""2-3 intelligent questions the USER could ask the AGENT to deepen their understanding. 
        These should be phrased as questions FROM the user TO the agent, helping users discover blind spots 
        and explore areas they wouldn't have thought to investigate. 
        Format examples:
        - 'Could you explain how [Company X] handled [similar situation] in their trial?'
        - 'Can you walk me through the implications of [technical choice]?'
        - 'What would happen if we [alternative approach]?'
        - 'How does [our approach] compare to [industry standard]?'
        
        These questions should:
        1. Reveal non-obvious insights or alternatives
        2. Build on the current discussion context  
        3. Help users learn what experts would ask
        4. Open doors to deeper technical or strategic discussions
        
        NOT questions the agent asks the user about resources, timelines, or logistics."""
    )
    
    references_list: List[str] = Field(
        default_factory=list, 
        description="""Scientific citations and references supporting the response.
        Format: 
        - Author et al. Title. Journal/Source Year;Volume(Issue):Pages
        - FDA/EMA Guidance Title, Year
        - NCT Number, Trial Name, Sponsor, Year
        Include only verifiable, real references."""
    )


class FormalSectionDraftResponse(BaseModel):
    """Response model for formal FDA-compliant protocol section drafts"""
    
    message: str = Field(
        description="""Complete, formally written protocol section text ready for FDA submission.
        Written in the formal style and language required for clinical trial protocols.
        Follows FDA, EMA, and ICH guidelines for protocol writing.
        Uses precise medical and regulatory terminology.
        Structured according to standard protocol section organization.
        Should be publication-ready and regulatory-compliant."""
    )
    
    references_list: List[str] = Field(
        default_factory=list,
        description="""Complete list of all references cited in the formal section.
        Format:
        - Author et al. Title. Journal/Source Year;Volume(Issue):Pages
        - FDA/EMA Guidance Title, Year
        - NCT Number, Trial Name, Sponsor, Year
        All references must be verifiable and real."""
    )
    
    follow_up_questions: List[str] = Field(
        default_factory=list,
        description="Should always be empty list [] after formal section is delivered"
    )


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
    message: str = Field(description="Main response content")
    sections_integrated: List[str]  # List of section names that were integrated
    protocol_metadata: Dict[str, Any]  # Protocol ID, title, version, generation date, etc.
    validation_results: Dict[str, Any]  # Validation scores, issues, warnings, recommendations