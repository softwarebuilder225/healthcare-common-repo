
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


class FormFieldType(enum.Enum):
    TEXT        = "text"
    TEXTAREA    = "textarea" 
    NUMBER      = "number"
    SELECT      = "select"
    MULTISELECT = "multiselect"
    CHECKBOX    = "checkbox"
    RADIO       = "radio"
    DATE        = "date"
    TIME        = "time"
    DATETIME    = "datetime"
    EMAIL       = "email"
    PHONE       = "phone"
    URL         = "url"
    FILE        = "file"
    IMAGE       = "image"
    SIGNATURE   = "signature"
    ADDRESS     = "address"
    BOOLEAN     = "boolean"
    

class FormStatus(enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    ARCHIVED = "archived"
    UNDER_REVIEW = "under_review"
    VERIFIED = "verified"
    REQUIRES_UPDATE = "requires_update"


class MetricValueType(enum.Enum):
    """Types of metric values that can be stored for a metric """
    NUMERIC = "numeric"     # For numeric values (int, float)
    BOOLEAN = "boolean"     # For yes/no values
    RATING = "rating"       # For ratings (1-5, 1-10, etc.)
    TEXT = "text"           # For short text values
    LIST = "list"           # For arrays of values
    JSON = "json"           # For structured data
    DATE = "date"           # For date values


class MetricCategory(enum.Enum):
    """Types of metrics that can be stored for a site"""
    PERFORMANCE = "performance"  
    OPERATIONAL = "operational"  
    QUALITY = "quality"       
    COMPLIANCE = "compliance"      
    FINANCIAL = "financial"       
    OTHER = "other"           

class DataCollectionMethod(enum.Enum):
    """Methods of collecting data from public sources"""
    API        = "api"
    SCRAPING   = "scraping" 
    PURCHASED  = "purchased"
    MANUAL     = "manual"
    IMPORT     = "import"
    WEBHOOK    = "webhook"

class DataValueType(enum.Enum):
    """Data types for stored values (for casting)"""
    TEXT     = "text"
    NUMBER   = "number"
    BOOLEAN  = "boolean"
    DATE     = "date"
    DATETIME = "datetime"
    ARRAY    = "array"
    JSON     = "json"
    EMAIL    = "email"
    PHONE    = "phone"
    URL      = "url"