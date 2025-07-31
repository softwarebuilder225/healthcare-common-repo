# Import all manage-related models to ensure they're registered with SQLAlchemy
from .claim_register_site import (
    ClaimSiteRequest, 
    RegisterSiteRequest, 
    RequestSiteStatus
)

__all__ = [
    'ClaimSiteRequest', 'RegisterSiteRequest', 'RequestSiteStatus'
]