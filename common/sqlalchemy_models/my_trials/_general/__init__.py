# Import all general trial models to ensure they're registered with SQLAlchemy
# Import order matters to avoid circular dependencies

# Import my_trials (main entity)
from .my_trials import MyTrials, MyTrialsInfo, MyTrialsDocuments, MyTrialsTeamMember, MyTrialsStatus

# Import agent models
from .agent import AgentMaster, AgentState, AgentModelList

# Import sections models
from .sections import SectionList, SectionAgentSettings, SectionInfo

# Import chat models
from .chat import Conversation, ConversationMessage, ConversationSummary

# Import shared chat models
from .shared_chat import SharedConversation, SharedConversationMessage, SharedConversationSummary

__all__ = [
       
    # My Trial models
    'MyTrials', 'MyTrialsInfo', 'MyTrialsDocuments', 'MyTrialsTeamMember', 'MyTrialsStatus',
    
    # Agent models
    'AgentMaster', 'AgentState', 'AgentModelList',
    
    # Section models
    'SectionList', 'SectionAgentSettings', 'SectionInfo',
    
    # Chat models
    'Conversation', 'ConversationMessage', 'ConversationSummary',
    
    # Shared chat models
    'SharedConversation', 'SharedConversationMessage', 'SharedConversationSummary',
]