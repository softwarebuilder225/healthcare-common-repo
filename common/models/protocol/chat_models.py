from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union

# ------------------------------------------------
# Form Models
# ------------------------------------------------

class EnterSectionChatForm(BaseModel):
    """Form for entering a section chat"""
    
    user_id: int
    active_org_id: int
    protocol_id: int  
    section_id: int


class GetConversationsForSectionForm(BaseModel):
    """Form for getting all conversations for a section"""
    
    user_id: int
    protocol_id: int
    section_id: int


class GetConversationHistoryForm(BaseModel):
    """Form for getting conversation history"""
    user_id: int
    protocol_id: int
    conversation_id: int


class StartConversationForm(BaseModel):
    """Form for starting a new conversation"""
    
    user_id: int
    protocol_id: int
    section_id: int
    section_type: str
    title: Optional[str] = None
    model_id: int



class SendMessageForm(BaseModel):
    """Form for sending a message"""
    
    user_id: int
    protocol_id: int
    conversation_id: int
    message: str
    model_id: int
    section_id: int
    section_type: str
    additional_metadata: Optional[Dict[str, Any]] = {}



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