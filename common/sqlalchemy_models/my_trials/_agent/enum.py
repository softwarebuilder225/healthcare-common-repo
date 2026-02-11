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



class KnowledgeBaseScope(enum.Enum):
    GLOBAL    = "global"
    PROTOCOL  = "protocol"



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

