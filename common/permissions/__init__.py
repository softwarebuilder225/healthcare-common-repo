"""
Permission management system for My Trials

Provides fine-grained access control with:
- Hierarchical permissions (Trial → Module → Deliverable → Section)
- Team-based access
- DENY override
- Redis-only caching (no in-memory cache; shared across all containers)
"""

from .permission_checker import PermissionChecker
from .dependencies import (
    require_trial_access,
    require_module_access,
    require_deliverable_access,
    require_section_access,
    get_current_user_permissions
)

__all__ = [
    "PermissionChecker",
    "require_trial_access",
    "require_module_access",
    "require_deliverable_access",
    "require_section_access",
    "get_current_user_permissions",
]
