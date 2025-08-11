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
class WorkflowType(enum.Enum):
    SECTION_APPROVAL    = "section_approval"
    PROTOCOL_APPROVAL   = "protocol_approval"

class WorkflowStageType(enum.Enum):
    INITIAL_SUBMIT      = "initial_submit"
    REVIEW              = "review" 
    APPROVE             = "approve"

class ContentLockStatus(enum.Enum):
    UNLOCKED            = "unlocked"
    LOCKED              = "locked"
    SYSTEM_LOCKED       = "system_locked"

class ContentVersionStatus(enum.Enum):
    DRAFT               = "draft"
    AI_GENERATED        = "ai_generated"
    SUBMITTED           = "submitted"
    IN_REVIEW           = "in_review"
    APPROVED            = "approved"
    REJECTED            = "rejected"
    SUPERSEDED          = "superseded"

class WorkflowStatus(enum.Enum):
    NOT_STARTED         = "not_started"
    IN_PROGRESS         = "in_progress"
    PENDING_REVIEW      = "pending_review"
    UNDER_REVIEW        = "under_review"
    PENDING_APPROVAL    = "pending_approval" 
    APPROVED            = "approved"
    REJECTED            = "rejected"
    COMPLETED           = "completed"

class WorkflowAction(enum.Enum):
    SUBMIT_FOR_REVIEW   = "submit_for_review"
    SUBMIT_FOR_APPROVAL = "submit_for_approval"
    REQUEST_CHANGES     = "request_changes"
    REJECT              = "reject"
    APPROVE             = "approve"

class ProtocolRole(enum.Enum):
    """Roles for protocol team members"""
    ADMIN               = "admin" 
    EDITOR              = "editor"
    VIEWER              = "viewer"


# ----------------------------------------------------------------------------------------
# Agent Enums
# ----------------------------------------------------------------------------------------

class AgentType(enum.Enum):
    """Types of agents available in the system"""
    OBJECTIVES_ENDPOINTS = "objectives_endpoints"
    STUDY_DESIGN = "study_design"
    ELIGIBILITY_CRITERIA = "eligibility_criteria"
    STUDY_INTERVENTION = "study_intervention"
    SCHEDULE_ACTIVITIES = "schedule_activities"
    STATISTICAL_CONSIDERATIONS = "statistical_considerations"
    KNOWLEDGE_BASE = "knowledge_base"
    GENERATE_PROTOCOL = "generate_protocol"
    GENERAL_ASSISTANCE = "general_assistance"

