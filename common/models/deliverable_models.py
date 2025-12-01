"""
Models and configuration for deliverables and their sections
"""
from typing import List, Dict
from common.sqlalchemy_models.my_trials._general.enum import SectionType


class DeliverableSectionConfig:
    """
    Central configuration for deliverable section types.
    This defines which sections are considered "content" sections vs "virtual" sections
    for each deliverable type.
    """
    
    # Protocol content sections
    PROTOCOL_CONTENT_SECTIONS = [
        SectionType.OBJECTIVES_ENDPOINTS,
        SectionType.STUDY_DESIGN,
        SectionType.ELIGIBILITY_CRITERIA,
        SectionType.STUDY_INTERVENTION,
        SectionType.SCHEDULE_ACTIVITIES,
        SectionType.STATISTICAL_CONSIDERATIONS
    ]
    
    # Protocol content sections with labels for UI
    PROTOCOL_CONTENT_SECTIONS_WITH_LABELS = [
        {'value': SectionType.OBJECTIVES_ENDPOINTS.value, 'label': 'Objectives & Endpoints'},
        {'value': SectionType.STUDY_DESIGN.value, 'label': 'Study Design'},
        {'value': SectionType.ELIGIBILITY_CRITERIA.value, 'label': 'Eligibility Criteria'},
        {'value': SectionType.STUDY_INTERVENTION.value, 'label': 'Study Intervention'},
        {'value': SectionType.SCHEDULE_ACTIVITIES.value, 'label': 'Schedule of Activities'},
        {'value': SectionType.STATISTICAL_CONSIDERATIONS.value, 'label': 'Statistical Considerations'}
    ]
    
    # Clinical Study Report content sections
    CSR_CONTENT_SECTIONS = [
        SectionType.CSR_SYNOPSIS,
        SectionType.CSR_INTRODUCTION,
        SectionType.CSR_STUDY_OBJECTIVES,
        SectionType.CSR_INVESTIGATIONAL_PLAN,
        SectionType.CSR_STUDY_PATIENTS,
        SectionType.CSR_EFFICACY_EVALUATION,
        SectionType.CSR_SAFETY_EVALUATION,
        SectionType.CSR_DISCUSSION_CONCLUSIONS
    ]
    
    # CSR content sections with labels for UI
    CSR_CONTENT_SECTIONS_WITH_LABELS = [
        {'value': SectionType.CSR_SYNOPSIS.value, 'label': 'Synopsis'},
        {'value': SectionType.CSR_INTRODUCTION.value, 'label': 'Introduction'},
        {'value': SectionType.CSR_STUDY_OBJECTIVES.value, 'label': 'Study Objectives'},
        {'value': SectionType.CSR_INVESTIGATIONAL_PLAN.value, 'label': 'Investigational Plan'},
        {'value': SectionType.CSR_STUDY_PATIENTS.value, 'label': 'Study Patients'},
        {'value': SectionType.CSR_EFFICACY_EVALUATION.value, 'label': 'Efficacy Evaluation'},
        {'value': SectionType.CSR_SAFETY_EVALUATION.value, 'label': 'Safety Evaluation'},
        {'value': SectionType.CSR_DISCUSSION_CONCLUSIONS.value, 'label': 'Discussion & Conclusions'}
    ]
    
    @classmethod
    def get_content_sections(cls, deliverable_uq_id: str) -> List[SectionType]:
        """
        Get the list of content section types for a given deliverable type
        
        Args:
            deliverable_uq_id: The unique identifier of the deliverable type (e.g., "full_protocol", "clinical_study_report")
            
        Returns:
            List of SectionType enums that are considered content sections for this deliverable type
        """
        if deliverable_uq_id == "full_protocol":
            return cls.PROTOCOL_CONTENT_SECTIONS
        elif deliverable_uq_id == "clinical_study_report":
            return cls.CSR_CONTENT_SECTIONS
        else:
            return []
    
    @classmethod
    def get_content_sections_with_labels(cls, deliverable_uq_id: str) -> List[Dict[str, str]]:
        """
        Get the list of content section types with labels for a given deliverable type
        
        Args:
            deliverable_uq_id: The unique identifier of the deliverable type (e.g., "full_protocol", "clinical_study_report")
            
        Returns:
            List of dictionaries with 'value' and 'label' keys for each content section
        """
        if deliverable_uq_id == "full_protocol":
            return cls.PROTOCOL_CONTENT_SECTIONS_WITH_LABELS
        elif deliverable_uq_id == "clinical_study_report":
            return cls.CSR_CONTENT_SECTIONS_WITH_LABELS
        else:
            return []
