
import enum


class OrganizationType(enum.Enum):
    SITE        = "site"            # Clinical trial site
    SMO         = "smo"             # Site Management Organization
    CRO         = "cro"             # Contract Research Organization
    NETWORK     = "network"         # Site network
    HOSPITAL    = "hospital"        # Hospital system
    ACADEMIC    = "academic"        # Academic institution
    OTHER       = "other"           # Other organization types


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


class QuestionFormFieldType(enum.Enum):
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

class QuestionDataType(enum.Enum):
    STRING      = "string"          # Textual data
    INTEGER     = "integer"         # Whole numbers
    FLOAT       = "float"           # Decimal numbers
    BOOLEAN     = "boolean"         # True/False values
    DATE        = "date"            # Date values
    DATETIME    = "datetime"        # Date and time values
    TIME        = "time"            # Time values



class DataCollectionMethod(enum.Enum):
    """Methods of collecting data from public sources"""
    API        = "api"
    SCRAPING   = "scraping" 
    PURCHASED  = "purchased"
    MANUAL     = "manual"
    IMPORT     = "import"
    WEBHOOK    = "webhook"
