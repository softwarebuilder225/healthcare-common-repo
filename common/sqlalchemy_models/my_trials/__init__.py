# Import all trial models to ensure they're registered with SQLAlchemy
# Import order matters to avoid circular dependencies

# Import my_trials (main entity)
from .my_trials import MyTrials, MyTrialsInfo, MyTrialsDocuments, MyTrialsTeamMember, MyTrialsStatus

# Import all protocol models
from .protocol import *

__all__ = [
       
    # My Trial models
    'MyTrials', 'MyTrialsInfo', 'MyTrialsDocuments', 'MyTrialsTeamMember', 'MyTrialsStatus',
    
]