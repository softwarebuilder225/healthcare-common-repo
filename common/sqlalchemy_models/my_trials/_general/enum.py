import enum


# ----------------------------------------------------------------------------------------
# My Trials Enums
# ----------------------------------------------------------------------------------------

class MyTrialsStatus(enum.Enum):
    DRAFT       = "draft"
    IN_PROGRESS = "in_progress"
    IN_REVIEW   = "in_review"
    APPROVED    = "approved"
    FINALIZED   = "finalized"
    ARCHIVED    = "archived"


# ----------------------------------------------------------------------------------------
# Deliverable Enums
# ----------------------------------------------------------------------------------------

class DeliverableType(enum.Enum):
    """Types of regulatory and clinical trial deliverables"""
    # Strategy & Planning
    REG_STRATEGY_MEMO = "reg_strategy_memo"
    TPP_PROFILE = "tpp_profile"
    LABEL_GAP_ASSESS = "label_gap_assess"
    
    # Protocol Documents
    PROTOCOL_SYNOPSIS = "protocol_synopsis"
    FULL_PROTOCOL = "full_protocol"
    ELIG_CRITERIA_PKG = "elig_criteria_pkg"
    
    # Clinical Documents
    INVESTIGATOR_BROCHURE = "investigator_brochure"
    INFORMED_CONSENT_FORM = "informed_consent_form"
    STAT_ANALYSIS_PLAN = "stat_analysis_plan"
    
    # Meeting Materials
    PREIND_SLIDE_DECK = "preind_slide_deck"
    MEETING_REQUEST_LETTER = "meeting_request_letter"
    BRIEFING_PACKAGE = "briefing_package"
    MINUTES_RECON = "minutes_recon"
    EOP_MEETING_PACKAGE = "eop_meeting_package"
    
    # Designations
    ODD_DESIGNATION = "odd_designation"
    FASTTRACK_DESIGNATION = "fasttrack_designation"
    BT_RMAT_PRIME_PKG = "bt_rmat_prime_pkg"
    
    # Pediatric Plans
    IPSP_PLAN = "ipsp_plan"
    PIP_PLAN = "pip_plan"
    
    # Submission Materials
    IND_READINESS_MAP = "ind_readiness_map"
    CTA_IMPD_PACKAGE = "cta_impd_package"
    IND_AMENDMENTS = "ind_amendments"
    IND_ANNUAL_REPORT = "ind_annual_report"
    
    # Study Reports
    CLINICAL_STUDY_REPORT = "clinical_study_report"
    
    # NDA/BLA Module 2
    CLINICAL_OVERVIEW_25 = "clinical_overview_25"
    CLINICAL_SUMMARIES_27 = "clinical_summaries_27"
    NONCLINICAL_OVERVIEW_24 = "nonclinical_overview_24"
    NONCLINICAL_SUMMARIES_26 = "nonclinical_summaries_26"
    
    # Quality & Labeling
    QUALITY_OVERALL_SUMMARY = "quality_overall_summary"
    LABELING_PACK = "labeling_pack"
    
    # Advisory
    ADCOM_BRIEFING_BOOK = "adcom_briefing_book"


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
    Types of sections in a protocol and CSR.
    Includes both content sections (that go into the final protocol/CSR document)
    and virtual sections (for agent interactions like KB, general chat).
    """
    # Protocol content sections (appear in protocol document)
    OBJECTIVES_ENDPOINTS = "objectives_endpoints"
    STUDY_DESIGN = "study_design"
    ELIGIBILITY_CRITERIA = "eligibility_criteria"
    STUDY_INTERVENTION = "study_intervention"
    SCHEDULE_ACTIVITIES = "schedule_activities"
    STATISTICAL_CONSIDERATIONS = "statistical_considerations"
    
    # CSR content sections (appear in Clinical Study Report document)
    CSR_SYNOPSIS = "csr_synopsis"
    CSR_INTRODUCTION = "csr_introduction"
    CSR_STUDY_OBJECTIVES = "csr_study_objectives"
    CSR_INVESTIGATIONAL_PLAN = "csr_investigational_plan"
    CSR_STUDY_PATIENTS = "csr_study_patients"
    CSR_EFFICACY_EVALUATION = "csr_efficacy_evaluation"
    CSR_SAFETY_EVALUATION = "csr_safety_evaluation"
    CSR_DISCUSSION_CONCLUSIONS = "csr_discussion_conclusions"
    
    # Virtual sections (for agent interactions, not in protocol/CSR document)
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
    ARCHIVED            = "archived"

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
    # Protocol agents
    OBJECTIVES_ENDPOINTS = "objectives_endpoints"
    STUDY_DESIGN = "study_design"
    ELIGIBILITY_CRITERIA = "eligibility_criteria"
    STUDY_INTERVENTION = "study_intervention"
    SCHEDULE_ACTIVITIES = "schedule_activities"
    STATISTICAL_CONSIDERATIONS = "statistical_considerations"
    # CSR agents
    CSR_SYNOPSIS = "csr_synopsis"
    CSR_INTRODUCTION = "csr_introduction"
    CSR_STUDY_OBJECTIVES = "csr_study_objectives"
    CSR_INVESTIGATIONAL_PLAN = "csr_investigational_plan"
    CSR_STUDY_PATIENTS = "csr_study_patients"
    CSR_EFFICACY_EVALUATION = "csr_efficacy_evaluation"
    CSR_SAFETY_EVALUATION = "csr_safety_evaluation"
    CSR_DISCUSSION_CONCLUSIONS = "csr_discussion_conclusions"
    # Utility agents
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

