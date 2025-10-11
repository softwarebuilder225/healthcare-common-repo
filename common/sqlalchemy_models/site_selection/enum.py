import enum


# ----------------------------------------------------------------------------------------
# Site Selection Enums
# ----------------------------------------------------------------------------------------

class SiteSelectionStatus(enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED   = "completed"
    ARCHIVED    = "archived"

class SiteStatus(enum.Enum):
    SHORTLISTED            = "shortlisted"
    QUALIFIED              = "qualified"
    DISQUALIFIED           = "disqualified"
    IN_PROGRESS            = "in_progress"
    ARCHIVED               = "archived"


# ----------------------------------------------------------------------------------------
# Site Feasibility Enums
# ----------------------------------------------------------------------------------------

class ActivityType(enum.Enum):
    NOTE                = "note"
    DOCUMENT_UPLOAD     = "document_upload"
    STATUS_UPDATE       = "status_update"
    MEETING_SCHEDULED   = "meeting_scheduled"
    TASK_ASSIGNED       = "task_assigned"
    FOLLOW_UP_REQUEST   = "follow_up_request"

class PriorityType(enum.Enum):
    LOW                 = "low"
    MEDIUM              = "medium"
    HIGH                = "high"
    URGENT              = "urgent"