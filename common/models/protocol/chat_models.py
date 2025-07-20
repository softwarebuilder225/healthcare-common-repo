from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any, Union



class ConversationResponse(BaseModel):
    message: str
    questions_for_user: List[str] = []
    suggestions: List[str] = []
    should_finalize: bool = False
    finalization_triggered: bool = False
    completeness_info: Dict[str, Any] = {}
    knowledge_items_referenced: List[str] = []  # IDs of knowledge items used

