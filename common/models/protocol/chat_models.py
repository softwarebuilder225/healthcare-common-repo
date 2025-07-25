from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union

# ------------------------------------------------
# Form Models
# ------------------------------------------------

class EnterSectionChatForm(BaseModel):
    """Form for entering a section chat"""
    model_config = {"arbitrary_types_allowed": True}
    
    user_id: int
    active_org_id: int
    protocol_id: int  
    section_id: int


class GetConversationsForSectionForm(BaseModel):
    """Form for getting all conversations for a section"""
    model_config = {"arbitrary_types_allowed": True}
    
    user_id: int
    protocol_id: int
    section_id: int


class GetConversationHistoryForm(BaseModel):
    """Form for getting conversation history"""
    model_config = {"arbitrary_types_allowed": True}
    
    conversation_id: str


class StartConversationForm(BaseModel):
    """Form for starting a new conversation"""
    model_config = {"arbitrary_types_allowed": True}
    
    user_id: int
    protocol_id: int
    section_id: int
    title: Optional[str] = None
    model_id: int = Field(default=1, description="Default model ID")


class SendMessageForm(BaseModel):
    """Form for sending a message"""
    model_config = {"arbitrary_types_allowed": True}
    
    user_id: int
    active_org_id: int
    conversation_id: int
    message: str
    model_id: int = Field(default=1, description="Default model ID")
    metadata: Dict[str, Any] = {}


class SendMessageStreamForm(BaseModel):
    """Form for sending a streaming message"""
    model_config = {"arbitrary_types_allowed": True}
    
    user_id: int
    active_org_id: int
    conversation_id: int
    message: str
    model_id: int = Field(default=1, description="Default model ID")
    metadata: Dict[str, Any] = {}

# ------------------------------------------------
# Internal Request Models
# ------------------------------------------------

class StartConversationRequest(BaseModel):

    protocol_id  : int
    user_id      : int
    section_id   : int
    section_type : Optional[str] = None  
    model_id     : int
    title        : Optional[str] = None


class SendMessageRequest(BaseModel):

    protocol_id     : int
    user_id         : int
    conversation_id : int
    message         : str
    model_id        : int
    metadata        : Dict[str, Any] = {}

# ------------------------------------------------
# Response Models
# ------------------------------------------------

class ConversationResponse(BaseModel):
    message: str
    questions_for_user: List[str] = []
    suggestions: List[str] = []
    should_finalize: bool = False
    finalization_triggered: bool = False
    completeness_info: Dict[str, Any] = {}
    knowledge_items_referenced: List[str] = []  # IDs of knowledge items used


class ConversationSummaryResponse(BaseModel):
    summary_type: str
    content: str
    key_topics: List[str]
    important_facts: List[str]
    user_preferences: Dict[str, Any]