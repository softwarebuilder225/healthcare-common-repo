from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union


##########################
#### pydantic models #####
##########################
class StartConversationRequest(BaseModel):
    model_config = {"arbitrary_types_allowed": True}
    
    protocol_id: int
    user_id: int
    section_type: str
    model_id: int
    title: Optional[str] = None

class GetConversationsRequest(BaseModel):
    model_config = {"arbitrary_types_allowed": True}

    protocol_id: int
    user_id: int
    section_type: str


class SendMessageRequest(BaseModel):
    model_config = {"arbitrary_types_allowed": True}
    
    protocol_id: int  
    user_id: int
    conversation_id: int  
    message: str
    model_id: int
    metadata: Dict[str, Any] = {}


class ConversationResponse(BaseModel):
    message: str
    questions_for_user: List[str] = []
    suggestions: List[str] = []
    should_finalize: bool = False
    finalization_triggered: bool = False
    completeness_info: Dict[str, Any] = {}
    knowledge_items_referenced: List[str] = []  # IDs of knowledge items used


class ApproveSectionRequest(BaseModel):
    
    protocol_id: int  
    user_id: int
    section_id: int

class ConversationSummaryResponse(BaseModel):
    summary_type: str
    content: str
    key_topics: List[str]
    important_facts: List[str]
    user_preferences: Dict[str, Any]