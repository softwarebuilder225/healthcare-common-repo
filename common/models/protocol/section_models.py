from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any, Union

from common.sqlalchemy_models.protocol.enum import EndpointType, StudyType, StudyPhase, AllocationMethod, BlindingType

# Base models
class TimePoint(BaseModel):
    visit_name: str
    visit_number: int
    time_description: str  # "Day 1", "Week 4", etc.
    window: Optional[str] = None  # "±3 days"

class Assessment(BaseModel):
    name: str
    description: str
    frequency: str
    special_instructions: Optional[str] = None

# Section-specific models
class ObjectiveEndpoint(BaseModel):
    type: EndpointType
    description: str
    rationale: str
    success_criteria: Optional[str] = None
    statistical_considerations: Optional[str] = None

class ObjectivesEndpointsSection(BaseModel):
    primary_objectives: List[str] = Field(min_items=1)
    secondary_objectives: List[str] = []
    exploratory_objectives: List[str] = []
    primary_endpoints: List[ObjectiveEndpoint] = Field(min_items=1)
    secondary_endpoints: List[ObjectiveEndpoint] = []
    exploratory_endpoints: List[ObjectiveEndpoint] = []
    
    @validator('primary_endpoints')
    def validate_primary_endpoints(cls, v):
        if not any(ep.type == EndpointType.PRIMARY for ep in v):
            raise ValueError('At least one primary endpoint must be of type PRIMARY')
        return v

class StudyDesignSection(BaseModel):
    study_type: StudyType
    study_phase: StudyPhase
    study_design_description: str
    allocation_method: AllocationMethod
    blinding_strategy: BlindingType
    control_type: Optional[str] = None  # "Placebo", "Active Comparator", etc.
    randomization_ratio: Optional[str] = None  # "1:1", "2:1", etc.
    stratification_factors: List[str] = []
    number_of_arms: int = Field(ge=1)
    treatment_duration: str
    follow_up_duration: str
    study_population_size: Optional[int] = None
    study_rationale: str

class AgeRange(BaseModel):
    min_age: Optional[int] = None
    max_age: Optional[int] = None
    min_age_unit: str = "years"
    max_age_unit: str = "years"
    special_populations: List[str] = []  # "Elderly", "Pediatric", etc.

class EligibilityCriteriaSection(BaseModel):
    target_indication: str
    target_population: str
    age_range: AgeRange
    inclusion_criteria: List[str] = Field(min_items=3)
    exclusion_criteria: List[str] = Field(min_items=3)
    concomitant_medications_allowed: List[str] = []
    concomitant_medications_prohibited: List[str] = []
    prior_therapy_requirements: List[str] = []
    laboratory_requirements: List[str] = []
    performance_status_requirements: Optional[str] = None
    contraception_requirements: Optional[str] = None

class Intervention(BaseModel):
    name: str
    type: str  # "Drug", "Device", "Procedure", etc.
    description: str
    dosage: Optional[str] = None
    route_of_administration: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None
    formulation: Optional[str] = None

class TreatmentArm(BaseModel):
    arm_name: str
    arm_description: str
    interventions: List[Intervention]
    number_of_subjects: Optional[int] = None

class StudyInterventionSection(BaseModel):
    investigational_product: Intervention
    control_intervention: Optional[Intervention] = None
    treatment_arms: List[TreatmentArm] = Field(min_items=1)
    dose_rationale: str
    administration_details: str
    concomitant_medications: List[str] = []
    prohibited_medications: List[str] = []
    dose_modifications: List[str] = []
    discontinuation_criteria: List[str] = []

class StudyVisit(BaseModel):
    visit_name: str
    visit_number: int
    timing: str  # "Screening", "Day 1", "Week 4", etc.
    window: Optional[str] = None
    assessments: List[Assessment]
    procedures: List[str] = []
    sample_collections: List[str] = []

class ScheduleActivitiesSection(BaseModel):
    study_periods: List[str] = ["Screening", "Treatment", "Follow-up"]
    screening_period_duration: str
    treatment_period_duration: str
    follow_up_period_duration: str
    study_visits: List[StudyVisit] = Field(min_items=3)
    assessments_schedule: Dict[str, List[str]]  # Assessment type -> visit names
    sample_collection_schedule: Dict[str, List[str]]
    early_termination_procedures: List[str] = []

class StatisticalAnalysis(BaseModel):
    analysis_name: str
    analysis_type: str  # "Primary", "Secondary", "Exploratory"
    endpoint: str
    statistical_method: str
    significance_level: float = 0.05
    power: Optional[float] = None
    effect_size: Optional[str] = None

class SampleSizeCalculation(BaseModel):
    primary_endpoint: str
    statistical_test: str
    effect_size: str
    power: float = 0.8
    significance_level: float = 0.05
    dropout_rate: float
    calculated_sample_size: int
    rationale: str

class StatisticalConsiderationsSection(BaseModel):
    analysis_populations: List[str] = ["Intent-to-Treat", "Per-Protocol", "Safety"]
    primary_analysis: StatisticalAnalysis
    secondary_analyses: List[StatisticalAnalysis] = []
    sample_size_calculation: SampleSizeCalculation
    randomization_method: str
    stratification_factors: List[str] = []
    interim_analysis_plan: Optional[str] = None
    missing_data_handling: str
    multiplicity_adjustments: List[str] = []
    software_to_be_used: List[str] = ["SAS", "R"]

class LiteratureSource(BaseModel):
    title: str
    authors: List[str] = []
    journal: Optional[str] = None
    publication_date: Optional[str] = None
    pmid: Optional[str] = None
    doi: Optional[str] = None
    url: Optional[str] = None
    summary: str
    relevance_score: Optional[float] = None

class RegulatoryReference(BaseModel):
    agency: str  # "FDA", "EMA", "ICH", etc.
    document_type: str  # "Guidance", "Regulation", "Guideline"
    title: str
    document_number: Optional[str] = None
    effective_date: Optional[str] = None
    url: Optional[str] = None
    key_requirements: List[str] = []
    applicable_sections: List[str] = []

class SimilarStudy(BaseModel):
    nct_id: Optional[str] = None
    title: str
    indication: str
    intervention: str
    phase: str
    status: str
    enrollment: Optional[int] = None
    primary_endpoint: Optional[str] = None
    results_summary: Optional[str] = None
    lessons_learned: List[str] = []

class SafetyConsideration(BaseModel):
    category: str  # "Known AE", "Drug Interaction", "Contraindication"
    description: str
    severity: str  # "Mild", "Moderate", "Severe"
    frequency: Optional[str] = None
    monitoring_requirements: List[str] = []
    mitigation_strategies: List[str] = []

class EfficacyBenchmark(BaseModel):
    indication: str
    treatment_line: str
    endpoint_type: str  # "OS", "PFS", "ORR", etc.
    historical_value: str
    confidence_interval: Optional[str] = None
    source_studies: List[str] = []
    standard_of_care: List[str] = []

class KnowledgeBaseSection(BaseModel):
    literature_sources: List[LiteratureSource] = []
    regulatory_references: List[RegulatoryReference] = []
    similar_studies: List[SimilarStudy] = []
    safety_considerations: List[SafetyConsideration] = []
    efficacy_benchmarks: List[EfficacyBenchmark] = []
    key_insights: List[str] = []
    research_gaps: List[str] = []
    recommendations: List[str] = []

class CompletenessAssessment(BaseModel):
    completeness: Dict[str, bool]
    score: float = Field(ge=0, le=1)
    missing_elements: List[str]
    ready_to_finalize: bool
    recommendations: List[str] = []

class GatheredInformation(BaseModel):
    """Extracted information from conversation for each section type"""
    # Common fields
    indication: Optional[str] = None
    molecule_name: Optional[str] = None
    study_phase: Optional[str] = None
    
    # Objectives & Endpoints specific
    primary_objectives: List[str] = []
    primary_endpoints: List[str] = []
    secondary_objectives: List[str] = []
    secondary_endpoints: List[str] = []
    
    # Study Design specific
    study_type: Optional[str] = None
    blinding_strategy: Optional[str] = None
    number_of_arms: Optional[int] = None
    treatment_duration: Optional[str] = None
    
    # Eligibility specific
    target_population: Optional[str] = None
    age_range: Optional[Dict] = None
    inclusion_criteria: List[str] = []
    exclusion_criteria: List[str] = []
    
    # Intervention specific
    investigational_product: Optional[Dict] = None
    dosage: Optional[str] = None
    route_of_administration: Optional[str] = None
    
    # Schedule specific
    study_visits: List[Dict] = []
    assessments: List[str] = []
    
    # Statistical specific
    primary_analysis_method: Optional[str] = None
    sample_size: Optional[int] = None
    power: Optional[float] = None


# Document Generation Models
class DocumentGenerationRequest(BaseModel):
    protocol_id: str
    template_id: str
    sections_to_include: List[str] = []  # If empty, include all approved sections
    custom_formatting: Dict[str, Any] = {}

class DocumentGenerationResponse(BaseModel):
    document_id: str
    file_path: str
    file_name: str
    sections_included: List[str]
    generation_status: str
    error_message: Optional[str] = None

# Section-specific union type for agent responses
SectionContent = Union[
    ObjectivesEndpointsSection,
    StudyDesignSection, 
    EligibilityCriteriaSection,
    StudyInterventionSection,
    ScheduleActivitiesSection,
    StatisticalConsiderationsSection
]

