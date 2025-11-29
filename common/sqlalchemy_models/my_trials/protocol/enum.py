import enum


# ----------------------------------------------------------------------------------------
# Chat Conversation Enums
# ----------------------------------------------------------------------------------------

class ConversationStatus(enum.Enum):
    INITIALIZING = "initializing"           # Agent is being set up for first message
    IN_PROGRESS = "in_progress"             # Agent is processing a message
    ACTIVE = "active"                        # Ready for new messages
    DRAFT_READY = "draft_ready"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"



# ----------------------------------------------------------------------------------------
# Section Enums
# ----------------------------------------------------------------------------------------


class SectionType(enum.Enum):
    """
    Types of sections in a protocol.
    Includes both content sections (that go into the final protocol document)
    and virtual sections (for agent interactions like KB, general chat).
    """
    # Content sections (appear in protocol document)
    OBJECTIVES_ENDPOINTS = "objectives_endpoints"
    STUDY_DESIGN = "study_design"
    ELIGIBILITY_CRITERIA = "eligibility_criteria"
    STUDY_INTERVENTION = "study_intervention"
    SCHEDULE_ACTIVITIES = "schedule_activities"
    STATISTICAL_CONSIDERATIONS = "statistical_considerations"
    
    # Virtual sections (for agent interactions, not in protocol document)
    KNOWLEDGE_BASE = "knowledge_base"           # Research/KB agent workspace
    GENERAL_CHAT = "general"                    # General protocol Q&A workspace
    BENCHMARKING = "benchmarking"               # Protocol comparison workspace
    DELTA = "delta"                             # Protocol delta/comparison workspace
    REGULATORY = "regulatory"                   # Regulatory guidance workspace
    MEDICAL_WRITING = "medical_writing"         # Medical writing style workspace



class SectionStatus(enum.Enum):
    NOT_STARTED         = "not_started"
    IN_PROGRESS         = "in_progress"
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
    AUTHOR              = "author"
    REVIEW              = "review" 
    APPROVE             = "approve"

class ContentVersionStatus(enum.Enum):
    DRAFT               = "draft"
    SUBMITTED           = "submitted"
    APPROVED            = "approved"
    REJECTED            = "rejected"
    SUPERSEDED          = "archived"

class WorkflowStatus(enum.Enum):
    NOT_STARTED         = "not_started"
    IN_PROGRESS         = "in_progress"
    COMPLETED           = "completed"
    PENDING             = "pending"
    

class WorkflowAction(enum.Enum):
    SUBMIT_FOR_REVIEW   = "submit_for_review"
    SUBMIT_FOR_APPROVAL = "submit_for_approval"
    REQUEST_CHANGES     = "request_changes"
    REJECT              = "reject"
    APPROVE             = "approve"

class CommentType(enum.Enum):
    COMMENT   = "comment"
    FEEDBACK  = "feedback"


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
    CONVERSATION_SUMMARY = "conversation_summary"


class AgentSectionType(enum.Enum):
    """
    Purpose/role of an agent instance in section_agent_settings.
    Determines how the agent is used within a protocol.
    """
    SECTION = "section"                      # Agent for generating protocol sections
    KNOWLEDGE_BASE = "knowledge_base"        # Research/KB agent for information lookup
    GENERAL = "general"                      # General protocol Q&A agent
    BENCHMARKING = "benchmarking"            # Protocol comparison/benchmarking agent
    DELTA = "delta"                          # Protocol delta/comparison agent
    REGULATORY = "regulatory"                # Regulatory guidance agent
    MEDICAL_WRITING = "medical_writing"      # Medical writing style agent

