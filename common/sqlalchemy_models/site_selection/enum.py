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


# ----------------------------------------------------------------------------------------
# Feasibility Form Enums
# ----------------------------------------------------------------------------------------

class FeasibilityFormStatus(enum.Enum):
    DRAFT               = "draft"
    ACTIVE              = "active"
    COMPLETED           = "completed"
    ARCHIVED            = "archived"

class FeasibilityFormResponseStatus(enum.Enum):
    SENT                = "sent"              # Form sent to organization
    VIEWED              = "viewed"            # Organization has viewed the form
    IN_PROGRESS         = "in_progress"       # Organization is filling out responses
    SUBMITTED           = "submitted"         # Organization has submitted responses
    UNDER_REVIEW        = "under_review"      # Sender is reviewing responses
    ACCEPTED            = "accepted"          # Sender accepted the responses
    REJECTED            = "rejected"          # Sender rejected the responses
    COMPLETED           = "completed"         # Final state - all done