import enum


# ----------------------------------------------------------------------------------------
# Chat Conversation Enums
# ----------------------------------------------------------------------------------------

class ConversationStatus(enum.Enum):
    INITIALIZING = "initializing"           # Agent is being set up for first message
    IN_PROGRESS = "in_progress"             # Agent is processing a message
    ACTIVE = "active"                        # Ready for new messages
    CLOSED = "closed"
    ARCHIVED = "archived"



# ----------------------------------------------------------------------------------------
# Knowledge Base Enums
# ----------------------------------------------------------------------------------------


class KnowledgeBaseType(enum.Enum):
    INTERNAL            = "internal"
    EXTERNAL            = "external"
    CLINICAL_TRIALS_GOV = "clinical_trials_gov"
    RESEARCH_AGENT      = "research_agent"
    PROTOCOL_SPECIFIC   = "protocol_specific"


# AgentType enum removed — agent_type is now a plain String column in AgentMaster.
# Add new agent types by inserting rows into the agent_master table (no migration needed).


# ----------------------------------------------------------------------------------------
# Agent Job Enums
# ----------------------------------------------------------------------------------------

class AgentJobType(enum.Enum):
    """Types of agent generation jobs"""
    GENERATE_NEW_DOC    = "generate_new_doc"    # Generate new document from template
    PATCH_EXISTING_DOC  = "patch_existing_doc"  # Patch sections in existing document
    SECTION_GENERATE    = "section_generate"    # Generate a single section
    VALIDATE_DOCUMENTS  = "validate_documents"  # Validate uploaded documents


class AgentJobStatus(enum.Enum):
    """Overall status of an agent job"""
    PENDING             = "pending"
    PLANNING            = "planning"
    IN_PROGRESS         = "in_progress"
    REVIEWING           = "reviewing"
    AWAITING_USER       = "awaiting_user"   # Waiting for user confirmation (e.g., patch plan review)
    COMPLETED           = "completed"
    FAILED              = "failed"
    CANCELLED           = "cancelled"


class AgentJobStepStatus(enum.Enum):
    """Status of an individual job step"""
    PENDING             = "pending"
    IN_PROGRESS         = "in_progress"
    COMPLETED           = "completed"
    FAILED              = "failed"
    SKIPPED             = "skipped"


class AgentJobStepStage(enum.Enum):
    """Pipeline stage that a job step belongs to"""
    PLANNING            = "planning"
    SECTION_GENERATE    = "section_generate"
    CONSISTENCY_REVIEW  = "consistency_review"
    TEMPLATE_PATCH      = "template_patch"
    FINALIZE            = "finalize"
    VALIDATION_PLANNING = "validation_planning"
    CHECK_EXECUTION     = "check_execution"
    SYNTHESIS           = "synthesis"

