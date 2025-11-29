# Import all protocol models to ensure they're registered with SQLAlchemy
# Import order matters to avoid circular dependencies

# Import enums first
from .enum import *

# Import my_protocol (main entity)
from .my_protocol import MyProtocol, ProtocolTrialInfo, ProtocolDocument, ProtocolTeamMember, MyProtocolUsageStatistics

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
    KnowledgeBaseResearchAgent,
    KnowledgeBaseResearchAgentEmbedding,
    KnowledgeBasePrivateDataSources,
    KnowledgeBasePrivateDataSourcesEmbedding,
    KnowledgeBaseResearchAgentResults
)

# Import generate models
from .generate import DocumentTemplate, GeneratedDocument

__all__ = [
    # Enums are exported by enum module
    
    # Protocol models
    'MyProtocol', 'ProtocolTrialInfo', 'ProtocolDocument', 'ProtocolTeamMember', 'MyProtocolUsageStatistics',
    
    # Approval models
    'WorkflowDefinition', 'WorkflowStage', 'WorkflowStageInstance',
    'SectionContentVersion', 'SectionContentComment', 'SectionCommentAnchor', 'SectionEventLog',

    # Knowledge base models
    'KnowledgeBase',
    'KnowledgeBaseResearchAgent',
    'KnowledgeBaseResearchAgentEmbedding',
    'KnowledgeBasePrivateDataSources',
    'KnowledgeBasePrivateDataSourcesEmbedding',
    'KnowledgeBaseResearchAgentResults',

    # Generate models
    'DocumentTemplate', 'GeneratedDocument'
]