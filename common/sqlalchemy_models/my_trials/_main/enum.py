"""
My Trial Enums - Reusable enums for trial hierarchy
"""

import enum


class TrialStatus(enum.Enum):
    """Trial status"""
    INITIALIZED = "initialized"    
    ACTIVE      = "active"
    ON_HOLD     = "on_hold"
    COMPLETED   = "completed"
    ARCHIVED    = "archived"


class ModuleType(enum.Enum):
    """Module types"""
    KSCRIBE              = "kscribe"
    SITE_SELECTION       = "site_selection"
    PRE_SCREENING        = "pre_screening"


class AccessLevel(enum.Enum):
    """Permission levels - simple and clear
    
    Three levels of access:
    - VIEW: Read-only access (GET APIs, view content)
    - MEMBER: Read + Write access (GET + POST/PUT/PATCH/DELETE APIs, edit content)
    - ADMIN: Read + Write + User Management (all MEMBER permissions + grant/revoke permissions)
    
    Special levels:
    - DENY: Explicit denial (overrides all grants from any source)
    - NONE: No access granted (default)
    """
    DENY        = "deny"          # Explicit denial (overrides all grants)
    NONE        = "none"          # No access
    VIEW        = "view"          # Read-only access
    MEMBER      = "member"        # Read + Write
    ADMIN       = "admin"         # Read + Write + User Management
    
    def __lt__(self, other):
        """Enable comparison: DENY < NONE < VIEW < MEMBER < ADMIN"""
        if not isinstance(other, AccessLevel):
            return NotImplemented
        order = [AccessLevel.DENY, AccessLevel.NONE, AccessLevel.VIEW, 
                 AccessLevel.MEMBER, AccessLevel.ADMIN]
        return order.index(self) < order.index(other)
    
    def __le__(self, other):
        return self == other or self < other
    
    def __gt__(self, other):
        return not self <= other
    
    def __ge__(self, other):
        return self == other or self > other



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
    GENERAL_INFORMATION = "general_information"
    OBJECTIVES_ENDPOINTS = "objectives_endpoints"
    STUDY_DESIGN = "study_design"
    ELIGIBILITY_CRITERIA = "eligibility_criteria"
    STUDY_INTERVENTION = "study_intervention"
    SCHEDULE_ACTIVITIES = "schedule_activities"
    STATISTICAL_CONSIDERATIONS = "statistical_considerations"
    
    # CSR content sections (appear in Clinical Study Report document)
    CSR_GENERAL_INFORMATION = "csr_general_information"
    CSR_SYNOPSIS = "csr_synopsis"
    CSR_INTRODUCTION = "csr_introduction"
    CSR_STUDY_OBJECTIVES = "csr_study_objectives"
    CSR_INVESTIGATIONAL_PLAN = "csr_investigational_plan"
    CSR_STUDY_PATIENTS = "csr_study_patients"
    CSR_EFFICACY_EVALUATION = "csr_efficacy_evaluation"
    CSR_SAFETY_EVALUATION = "csr_safety_evaluation"
    CSR_DISCUSSION_CONCLUSIONS = "csr_discussion_conclusions"
    
    # Virtual sections (for agent interactions, not in protocol/CSR document)
    KB_RESEARCH_AGENT = "kb_research_agent"     # Research/KB agent workspace
    GENERAL_CHAT = "general"                    # General protocol Q&A workspace
    BENCHMARKING = "benchmarking"               # Protocol comparison workspace
    DELTA = "delta"                             # Protocol delta/comparison workspace
    REGULATORY = "regulatory"                   # Regulatory guidance workspace
    MEDICAL_WRITING = "medical_writing"         # Medical writing style workspace
    # Generate pipeline agents (virtual sections for UI access control)
    GENERATE_DOCUMENTS = "generate_documents"                   # Generic document section writer
    GENERATE_EXISTING_DOCUMENTS = "generate_existing_documents" # Existing document replacement planner
    GENERATE_DOCUMENTS_PLANNER = "generate_documents_planner"   # Document generation planner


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
# Approval and Workflow Enums
# ----------------------------------------------------------------------------------------
class WorkflowType(enum.Enum):
    APPROVAL            = "approval"
    DIRECT              = "direct"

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
# Knowledge Base Enums
# ----------------------------------------------------------------------------------------

class KnowledgeBaseType(enum.Enum):
    """Source types for knowledge base entries"""
    DATA_HUB            = "data_hub"              # Uploaded documents
    CTGOV               = "ctgov"                 # ClinicalTrials.gov
    RESEARCH_AGENT      = "research_agent"        # Perplexity/web research