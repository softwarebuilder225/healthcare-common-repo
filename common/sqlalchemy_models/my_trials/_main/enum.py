"""
My Trial Enums - Reusable enums for trial hierarchy
"""

import enum


class TrialStatus(enum.Enum):
    """Trial status"""
    DRAFT       = "draft"
    ACTIVE      = "active"
    ON_HOLD     = "on_hold"
    COMPLETED   = "completed"
    ARCHIVED    = "archived"


class ModuleType(enum.Enum):
    """Module types"""
    PRE_SCREENING       = "pre_screening"
    SITE_SELECTION      = "site_selection"
    DELIVERABLES        = "deliverables"
    DATA_HUB            = "data_hub"


class AccessLevel(enum.Enum):
    """Permission levels - simple and clear"""
    NONE        = "none"
    VIEW        = "view"          # Can see but not edit
    EDIT        = "edit"          # Can view and edit
    MANAGE      = "manage"        # Can edit + manage users
    ADMIN       = "admin"         # Full control
