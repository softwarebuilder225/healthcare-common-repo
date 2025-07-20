import enum


# ----------------------------------------------------------------------------------------
# Chat Conversation Enums
# ----------------------------------------------------------------------------------------

class ConversationStatus(enum.Enum):
    ACTIVE = "active"
    DRAFT_READY = "draft_ready"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"



# ----------------------------------------------------------------------------------------
# Section Enums
# ----------------------------------------------------------------------------------------


class SectionType(enum.Enum):
    OBJECTIVES_ENDPOINTS = "objectives_endpoints"
    STUDY_DESIGN = "study_design"
    ELIGIBILITY_CRITERIA = "eligibility_criteria"
    STUDY_INTERVENTION = "study_intervention"
    SCHEDULE_ACTIVITIES = "schedule_activities"
    STATISTICAL_CONSIDERATIONS = "statistical_considerations"



class SectionStatus(enum.Enum):
    NOT_STARTED         = "not_started"
    DRAFT               = "draft"
    AI_GENERATED        = "ai_generated"
    IN_REVIEW           = "in_review"
    REVISION_REQUESTED  = "revision_requested"
    APPROVED            = "approved"
    LOCKED              = "locked"




    
# Enums for structured data
class StudyPhase(enum.Enum):
    PHASE_I = "Phase I"
    PHASE_II = "Phase II"
    PHASE_III = "Phase III"
    PHASE_IV = "Phase IV"
    PHASE_I_II = "Phase I/II"
    PHASE_II_III = "Phase II/III"

class StudyType(enum.Enum):
    INTERVENTIONAL = "Interventional"
    OBSERVATIONAL = "Observational"
    EXPANDED_ACCESS = "Expanded Access"

class BlindingType(enum.Enum):
    OPEN_LABEL = "Open Label"
    SINGLE_BLIND = "Single Blind"
    DOUBLE_BLIND = "Double Blind"
    TRIPLE_BLIND = "Triple Blind"

class EndpointType(enum.Enum):
    PRIMARY = "Primary"
    SECONDARY = "Secondary"
    EXPLORATORY = "Exploratory"

class AllocationMethod(enum.Enum):
    RANDOMIZED = "Randomized"
    NON_RANDOMIZED = "Non-Randomized"

# ----------------------------------------------------------------------------------------
# Knowledge Base Enums
# ----------------------------------------------------------------------------------------


class KnowledgeSourceType(enum.Enum):
    PUBMED = "pubmed"
    CLINICALTRIALS_GOV = "clinicaltrials_gov"
    FDA_GUIDANCE = "fda_guidance"
    EMA_GUIDANCE = "ema_guidance"
    COMPANY_DOCS = "company_docs"
    WEB_SEARCH = "web_search"


class KnowledgeBaseType(enum.Enum):
    INTERNAL            = "internal"
    EXTERNAL            = "external"
    CLINICAL_TRIALS_GOV = "clinical_trials_gov"
    RESEARCH_AGENT      = "research_agent"
    PROTOCOL_SPECIFIC   = "protocol_specific"



class KnowledgeBaseScope(enum.Enum):
    GLOBAL    = "global"
    PROTOCOL  = "protocol"


# ----------------------------------------------------------------------------------------
# Approval and Workflow Enums
# ----------------------------------------------------------------------------------------

class ContentVersionStatus(enum.Enum):
    DRAFT               = "draft"
    AI_GENERATED        = "ai_generated"
    SUBMITTED           = "submitted"
    IN_REVIEW           = "in_review"
    APPROVED            = "approved"
    REJECTED            = "rejected"
    SUPERSEDED          = "superseded"


class ApprovalAction(enum.Enum):
    SUBMIT_FOR_REVIEW   = "submit_for_review"
    APPROVE             = "approve"
    REJECT              = "reject"
    REQUEST_REVISION    = "request_revision"
    WITHDRAW            = "withdraw"
    REASSIGN            = "reassign"


class WorkflowAction(enum.Enum):
    SUBMIT_FOR_REVIEW = "submit_for_review"
    APPROVE           = "approve"
    REQUEST_REVISION  = "request_revision"
    REJECT            = "reject"
    LOCK              = "lock"
    UNLOCK            = "unlock"