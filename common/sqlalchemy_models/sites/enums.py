
import enum


class OrganizationType(enum.Enum):
    SITE        = "site"            # Clinical trial site
    SMO         = "smo"             # Site Management Organization
    CRO         = "cro"             # Contract Research Organization
    NETWORK     = "network"         # Site network
    HOSPITAL    = "hospital"        # Hospital system
    ACADEMIC    = "academic"        # Academic institution
    OTHER       = "other"           # Other organization types



class DataSource(enum.Enum):
    SITE_SUBMITTED = "site_submitted"
    SPONSOR_REQUESTED = "sponsor_requested"
    SCRAPED = "scraped"
    IMPORTED = "imported"
    MANUAL = "manual"


class MediaType(enum.Enum):
    PHOTO       = "photo"
    DOCUMENT    = "document"
    VIDEO       = "video"
    LOGO        = "logo"
    OTHER       = "other"


class SiteStatus(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"
    CLOSED = "closed"


class SiteRelationshipType(enum.Enum):
    PARENT = "parent"
    SUBSIDIARY = "subsidiary"
    AFFILIATE = "affiliate"
    NETWORK_MEMBER = "network_member"
    PARTNERSHIP = "partnership"
    SMO_MANAGED = "smo_managed"  # Specifically for sites managed by an SMO
    SMO_ENTITY = "smo_entity"    # For identifying the SMO itself


class FormQuestionType(enum.Enum):
    TEXT        = "text"
    TEXTAREA    = "textarea" 
    NUMBER      = "number"
    DATE        = "date"
    BOOLEAN     = "boolean"
    SELECT      = "select"
    MULTISELECT = "multiselect"
    FILE        = "file"
    EMAIL       = "email"
    PHONE       = "phone"


class FormSubmissionStatus(enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    VERIFIED = "verified"
    REJECTED = "rejected"
    REQUIRES_UPDATE = "requires_update"