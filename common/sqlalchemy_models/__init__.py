# Import all SQLAlchemy models in the correct order to avoid circular imports
# Base classes and enums first
from .base_class import Base

# Import standalone models (excluding ctgov_clone which has its own Base)
# from .ctgov_clone import *

# Independent models first
from .user import *
from .sites import *
from .site_selection import *  # Import site_selection after sites to handle circular dependencies
from .manage import *  # This should come after sites since it depends on KitsaSite
from .apps import *  # Import apps models after user to allow Organization -> OrgAppAccess relationship

# Import other model modules
from .operations import *
from .my_trials import *
from .mlops import *
from .modules import *
from .terms_and_cond import *
from .ehr.fhir import *
from .ehr.patschema import *
from .ctgov.embeddings import *
from .social import *
from .smart_match import *

# Make sure all models are properly registered
__all__ = [
    'Base',
]