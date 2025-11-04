# Import all protocol models to ensure they're registered with SQLAlchemy
# Import order matters to avoid circular dependencies

# Import enums first
from .enum import *

# Import base models without dependencies
from .agent import AgentMaster, AgentModelList

# Import my_protocol (main entity)
from .my_protocol import MyProtocol, ProtocolTrialInfo, ProtocolDocument, ProtocolTeamMember

# Import sections
from .sections import SectionList, SectionAgentRelation, SectionInfo

# Import chat models that depend on sections
from .chat import Conversation, ConversationMessage, ConversationSummary
from .shared_chat import SharedConversation, SharedConversationMessage, SharedConversationSummary

# Import agent state that depends on both sections and conversations
from .agent import AgentState

# Import approval models that depend on sections
from .approval import (
    WorkflowDefinition, 
    WorkflowStage, 
    WorkflowStageInstance,
    SectionContentVersion,
    SectionContentComment,
    SectionCommentAnchor,
    SectionEventLog
)

# Import knowledge base models
from .knowledge_base import (
    KnowledgeBase,
    ResearchQuery,
    KnowledgeBaseAgentResults,
    KnowledgeBaseAgentSummaries,
    KnowledgeBaseContent,
    KnowledgeBaseEmbeddings
)

# Import generate models
from .generate import DocumentTemplate, GeneratedDocument

__all__ = [
    # Enums are exported by enum module
    
    # Agent models
    'AgentMaster', 'AgentState', 'AgentModelList',
    
    # Protocol models
    'MyProtocol', 'ProtocolTrialInfo', 'ProtocolDocument', 'ProtocolTeamMember',
    
    # Section models
    'SectionList', 'SectionAgentRelation', 'SectionInfo',
    
    # Chat models
    'Conversation', 'ConversationMessage', 'ConversationSummary',
    'SharedConversation', 'SharedConversationMessage', 'SharedConversationSummary',
    
    # Approval models
    'WorkflowDefinition', 'WorkflowStage', 'WorkflowStageInstance',
    'SectionContentVersion', 'SectionContentComment', 'SectionCommentAnchor', 'SectionEventLog',

    # Knowledge base models
    'KnowledgeBase', 'ResearchQuery', 'KnowledgeBaseAgentResults',
    'KnowledgeBaseAgentSummaries', 'KnowledgeBaseContent', 'KnowledgeBaseEmbeddings',

    # Generate models
    'DocumentTemplate', 'GeneratedDocument'
]