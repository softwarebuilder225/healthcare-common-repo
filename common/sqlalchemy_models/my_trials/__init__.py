# Import all trial models to ensure they're registered with SQLAlchemy
# Import order matters to avoid circular dependencies

# Import general trial models
from ._general import *

# Import all protocol models
from .protocol import *

__all__ = [
    # All exports from _general and protocol
]