# Import all general trial models to ensure they're registered with SQLAlchemy
# Import order matters to avoid circular dependencies

# Import enums first
from .enum import *

# Import my_trials (main entity)
from .my_trials import MyTrials, MyTrialsInfo, MyTrialsDocuments, MyTrialsTeamMember, RefDeliverables, MyTrialsDeliverables, MyTrialsDeliverablesTrialContext

# Import agent models
from .agent import AgentMaster, AgentState, AgentModelList

# Import sections models
from .sections import SectionList, SectionAgentSettings, SectionInfo

# Import chat models
from .chat import Conversation, ConversationMessage, ConversationSummary

# Import shared chat models
from .shared_chat import SharedConversation, SharedConversationMessage, SharedConversationSummary

# Import knowledge base models
from .knowledge_base import (
    KnowledgeBase,
    KnowledgeBaseResearchAgent,
    KnowledgeBaseResearchAgentEmbedding,
    KnowledgeBasePrivateDataSources,
    KnowledgeBasePrivateDataSourcesEmbedding,
    KnowledgeBaseResearchAgentResults
)

# Import generate models
from .generate import DocumentTemplate, GeneratedDocument

# Import approval models
from .approval import (
    WorkflowDefinition,
    WorkflowStage,
    WorkflowStageInstance,
    SectionContentVersion,
    SectionContentComment,
    SectionCommentAnchor,
    SectionEventLog
)

__all__ = [
       
    # My Trial models
    'MyTrials', 'MyTrialsInfo', 'MyTrialsDocuments', 'MyTrialsTeamMember', 'RefDeliverables', 'MyTrialsDeliverables', 'MyTrialsDeliverablesTrialContext',
    
    # Agent models
    'AgentMaster', 'AgentState', 'AgentModelList',
    
    # Section models
    'SectionList', 'SectionAgentSettings', 'SectionInfo',
    
    # Chat models
    'Conversation', 'ConversationMessage', 'ConversationSummary',
    
    # Shared chat models
    'SharedConversation', 'SharedConversationMessage', 'SharedConversationSummary',
    
    # Knowledge base models
    'KnowledgeBase',
    'KnowledgeBaseResearchAgent',
    'KnowledgeBaseResearchAgentEmbedding',
    'KnowledgeBasePrivateDataSources',
    'KnowledgeBasePrivateDataSourcesEmbedding',
    'KnowledgeBaseResearchAgentResults',
    
    # Generate models
    'DocumentTemplate', 'GeneratedDocument',
    
    # Approval models
    'WorkflowDefinition', 'WorkflowStage', 'WorkflowStageInstance',
    'SectionContentVersion', 'SectionContentComment', 'SectionCommentAnchor', 'SectionEventLog',
]