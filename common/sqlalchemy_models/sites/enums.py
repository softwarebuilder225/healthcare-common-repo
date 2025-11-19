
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
    TEXT                    = "text"
    TEXTAREA                = "textarea" 
    NUMBER                  = "number"
    SELECT                  = "select"
    MULTISELECT             = "multiselect"
    MULTISELECT_WITH_OTHER  = "multiselect_with_other"
    CHECKBOX                = "checkbox"
    RADIO                   = "radio"
    DATE                    = "date"
    TIME                    = "time"
    DATETIME                = "datetime"
    EMAIL                   = "email"
    PHONE                   = "phone"
    URL                     = "url"
    FILE                    = "file"
    IMAGE                   = "image"
    SIGNATURE               = "signature"
    ADDRESS                 = "address"
    BOOLEAN                 = "boolean"
    JSON                    = "json"
    RICHTEXT                = "richtext"

class QuestionDataType(enum.Enum):
    ARRAY       = "array"           # List of values
    BOOLEAN     = "boolean"         # True/False values
    DATE        = "date"            # Date values
    DATETIME    = "datetime"        # Date and time values
    TIME        = "time"            # Time values    STRING      = "string"          # Textual data
    FLOAT       = "float"           # Decimal numbers
    INTEGER     = "integer"         # Whole numbers
    JSON        = "json"
    STRING      = "string"          # Textual data
