import enum


# ----------------------------------------------------------------------------------------
# Site Finder Enums
# ----------------------------------------------------------------------------------------

class SiteFinderStatus(enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED   = "completed"
    ARCHIVED    = "archived"


class SiteStatus(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"
    CLOSED = "closed"