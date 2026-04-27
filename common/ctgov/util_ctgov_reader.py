"""
CTGov Data Reader - Read and format ClinicalTrials.gov data from database

This utility reads trial data from the ctgov schema (in db_m database) and
formats it into structured text blocks optimized for semantic search embeddings.
"""

import logging
from collections import defaultdict
from typing import List, Dict, Any, Optional
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from common.sqlalchemy_models.ctgov_clone import (
    Studies,
    Eligibilities,
    Sponsors,
    Conditions,
    Keywords,
    Interventions,
    IdInformation,
    DetailedDescriptions,
    Designs,
    DesignOutcomes,
    DesignGroups,
    BrowseConditions,
    Facilities,
    ResultGroups,
    ParticipantFlows,
    OutcomeMeasures,
    OutcomeMeasurements,
    ReportedEvents,
    OutcomeAnalyses,
    OutcomeAnalysisGroups,
)

logger = logging.getLogger(__name__)

_SPONSOR_CLASS_MAP = {
    "INDUSTRY": "INDUSTRY",
    "NIH": "NIH",
    "FED": "OTHER_GOV",
    "U.S. Fed": "OTHER_GOV",
    "OTHER": "OTHER",
    "NETWORK": "OTHER",
    "INDIV": "OTHER",
    "Unknown": "OTHER",
}

_PHASE_MAP = {
    "Phase 1": "PHASE1",
    "Phase 2": "PHASE2",
    "Phase 3": "PHASE3",
    "Phase 4": "PHASE4",
    "Phase 1/Phase 2": "PHASE1_PHASE2",   # distinct from Phase 2/3; not pivotal
    "Phase 2/Phase 3": "PHASE2_PHASE3",
    "Early Phase 1": "EARLY_PHASE1",
    "N/A": "NA",
}


def normalize_sponsor_class(raw_agency_class: Optional[str]) -> Optional[str]:
    if not raw_agency_class:
        return None
    return _SPONSOR_CLASS_MAP.get(raw_agency_class, "OTHER")


def normalize_phase(raw_phase: Optional[str]) -> str:
    return _PHASE_MAP.get(raw_phase or "", "NA")


def derive_is_pivotal(trial_data: Dict[str, Any]) -> bool:
    phase = trial_data.get('phase_normalized', 'NA')
    purpose = (trial_data.get('study_design') or [{}])[0].get('primary_purpose') or ''
    enrollment = trial_data.get('enrollment') or 0
    return (
        phase in ('PHASE3', 'PHASE2_PHASE3')
        and purpose.upper() == 'TREATMENT'
        and enrollment >= 100
    )


def _numeric(value: Any) -> Optional[float]:
    return float(value) if value is not None else None


def _serialize_measurement(measurement: OutcomeMeasurements, result_group_map: Dict[str, str]) -> Dict[str, Any]:
    return {
        'ctgov_group_code': measurement.ctgov_group_code,
        'group_title': result_group_map.get(measurement.ctgov_group_code, measurement.ctgov_group_code),
        'classification': measurement.classification,
        'category': measurement.category,
        'title': measurement.title,
        'description': measurement.description,
        'param_type': measurement.param_type,
        'param_value': measurement.param_value,
        'param_value_num': _numeric(measurement.param_value_num),
        'dispersion_type': measurement.dispersion_type,
        'dispersion_value': measurement.dispersion_value,
        'dispersion_value_num': _numeric(measurement.dispersion_value_num),
        'dispersion_lower_limit': _numeric(measurement.dispersion_lower_limit),
        'dispersion_upper_limit': _numeric(measurement.dispersion_upper_limit),
        'explanation_of_na': measurement.explanation_of_na,
    }


def _serialize_analysis(
    analysis: OutcomeAnalyses,
    group_codes: List[str],
    result_group_map: Dict[str, str],
) -> Dict[str, Any]:
    group_titles = [
        result_group_map.get(code, code)
        for code in group_codes
        if code
    ]
    return {
        'id': analysis.id,
        'outcome_id': analysis.outcome_id,
        'group_titles': group_titles,
        'group_codes': group_codes,
        'non_inferiority_type': analysis.non_inferiority_type,
        'non_inferiority_description': analysis.non_inferiority_description,
        'param_type': analysis.param_type,
        'param_value': _numeric(analysis.param_value),
        'dispersion_type': analysis.dispersion_type,
        'dispersion_value': _numeric(analysis.dispersion_value),
        'p_value_modifier': analysis.p_value_modifier,
        'p_value': analysis.p_value,
        'ci_n_sides': analysis.ci_n_sides,
        'ci_percent': _numeric(analysis.ci_percent),
        'ci_lower_limit': _numeric(analysis.ci_lower_limit),
        'ci_upper_limit': _numeric(analysis.ci_upper_limit),
        'ci_upper_limit_na_comment': analysis.ci_upper_limit_na_comment,
        'p_value_description': analysis.p_value_description,
        'method': analysis.method,
        'method_description': analysis.method_description,
        'estimate_description': analysis.estimate_description,
        'groups_description': analysis.groups_description,
        'other_analysis_description': analysis.other_analysis_description,
    }


class CTGovDataReader:
    """
    Reads and formats ClinicalTrials.gov trial data from database.
    
    Formats data into structured text blocks that are optimized for:
    - Semantic search with embeddings
    - Human readability
    - Complete trial information capture
    """
    
    def __init__(self, db_session: AsyncSession):
        """
        Initialize reader with database session.
        
        Args:
            db_session: AsyncSession for db_m database (contains ctgov schema)
        """
        self.db_session = db_session

    async def read_trial_data(self, nct_id: str) -> Optional[Dict[str, Any]]:
        """
        Read all trial data for a given NCT ID.
        
        Args:
            nct_id: NCT ID of the trial (e.g., "NCT12345678")
            
        Returns:
            Dictionary with all trial information, or None if not found
        """
        try:
            # Get Studies Data
            studies_result = await self.db_session.execute(
                select(Studies).where(Studies.nct_id == nct_id)
            )
            studies_row = studies_result.scalar_one_or_none()
            
            if not studies_row:
                logger.warning(f"Trial not found: {nct_id}")
                return None
            
            studies = {
                'nct_id': studies_row.nct_id,
                'brief_title': studies_row.brief_title,
                'official_title': studies_row.official_title,
                'study_type': studies_row.study_type,
                'phase': studies_row.phase,
                'overall_status': studies_row.overall_status,
                'enrollment': studies_row.enrollment,
                'enrollment_type': studies_row.enrollment_type,
                'completion_date': studies_row.completion_date,
                'results_first_submitted_date': studies_row.results_first_submitted_date,
            }
            
            # Get Eligibilities
            eligibilities_result = await self.db_session.execute(
                select(Eligibilities).where(Eligibilities.nct_id == nct_id)
            )
            eligibilities_row = eligibilities_result.scalar_one_or_none()
            
            eligibilities = {}
            if eligibilities_row:
                eligibilities = {
                    'criteria': eligibilities_row.criteria,
                    'gender_based': eligibilities_row.gender_based,
                    'gender': eligibilities_row.gender,
                    'minimum_age': eligibilities_row.minimum_age,
                    'maximum_age': eligibilities_row.maximum_age,
                    'healthy_volunteers': eligibilities_row.healthy_volunteers,
                    'adult': eligibilities_row.adult,
                    'child': eligibilities_row.child,
                    'older_adult': eligibilities_row.older_adult,
                }
            
            # Get Sponsors
            sponsors_result = await self.db_session.execute(
                select(Sponsors).where(Sponsors.nct_id == nct_id)
            )
            sponsors_rows = sponsors_result.scalars().all()
            
            lead_sponsor = {}
            collab_sponsors = {'collab_sponsors': []}
            lead_sponsor_class = None
            for sponsor in sponsors_rows:
                if sponsor.lead_or_collaborator == 'lead':
                    lead_sponsor = {'lead_sponsor': sponsor.name}
                    lead_sponsor_class = normalize_sponsor_class(sponsor.agency_class)
                else:
                    collab_sponsors['collab_sponsors'].append(sponsor.name)
            
            # Get ID Information (other trial identifiers)
            id_info_result = await self.db_session.execute(
                select(IdInformation).where(IdInformation.nct_id == nct_id)
            )
            id_info_rows = id_info_result.scalars().all()
            id_information = {'id_information': []}
            for id_info in id_info_rows:
                id_information['id_information'].append({
                    'id_source': id_info.id_source,
                    'id_value': id_info.id_value,
                    'id_type': id_info.id_type,
                    'id_type_description': id_info.id_type_description,
                })
            
            # Get Conditions
            conditions_result = await self.db_session.execute(
                select(Conditions).where(Conditions.nct_id == nct_id)
            )
            conditions_rows = conditions_result.scalars().all()
            conditions = {'conditions': [c.name for c in conditions_rows]}
            
            # Get Keywords
            keywords_result = await self.db_session.execute(
                select(Keywords).where(Keywords.nct_id == nct_id)
            )
            keywords_rows = keywords_result.scalars().all()
            keywords = {'keywords': [k.name for k in keywords_rows]}
            
            # Get Interventions
            interventions_result = await self.db_session.execute(
                select(Interventions).where(Interventions.nct_id == nct_id)
            )
            interventions_rows = interventions_result.scalars().all()
            interventions = {'interventions': []}
            for intervention in interventions_rows:
                interventions['interventions'].append({
                    'intervention_type': intervention.intervention_type,
                    'intervention_name': intervention.name,
                    'intervention_description': intervention.description,
                })
            
            # Get Detailed Descriptions
            detailed_desc_result = await self.db_session.execute(
                select(DetailedDescriptions).where(DetailedDescriptions.nct_id == nct_id)
            )
            detailed_desc_row = detailed_desc_result.scalar_one_or_none()
            detailed_descriptions = {}
            if detailed_desc_row:
                detailed_descriptions = {'detailed_description': detailed_desc_row.description}
            
            # Get Study Design
            design_result = await self.db_session.execute(
                select(Designs).where(Designs.nct_id == nct_id)
            )
            design_row = design_result.scalar_one_or_none()
            study_design = {'study_design': []}
            if design_row:
                study_design = {'study_design': [{
                    'allocation': design_row.allocation,
                    'intervention_model': design_row.intervention_model,
                    'observational_model': design_row.observational_model,
                    'primary_purpose': design_row.primary_purpose,
                    'time_perspective': design_row.time_perspective,
                    'masking': design_row.masking,
                    'masking_description': design_row.masking_description,
                   'intervention_model_description': design_row.intervention_model_description,
                }]}
            
            # Get Design Outcomes
            design_outcomes_result = await self.db_session.execute(
                select(DesignOutcomes).where(DesignOutcomes.nct_id == nct_id)
            )
            design_outcomes_rows = design_outcomes_result.scalars().all()
            design_outcomes = {'design_outcomes': []}
            for outcome in design_outcomes_rows:
                design_outcomes['design_outcomes'].append({
                    'outcome_type': outcome.outcome_type,
                    'outcome_measure': outcome.measure,
                    'outcome_time_frame': outcome.time_frame,
                    'outcome_population': outcome.population,
                    'outcome_description': outcome.description,
                })
            
            # Get Design Groups
            design_groups_result = await self.db_session.execute(
                select(DesignGroups).where(DesignGroups.nct_id == nct_id)
            )
            design_groups_rows = design_groups_result.scalars().all()
            design_groups = {'design_groups': []}
            for group in design_groups_rows:
                design_groups['design_groups'].append({
                    'group_type': group.group_type,
                    'group_title': group.title,
                    'group_description': group.description,
                })
            
            # Get MeSH conditions
            browse_rows = (await self.db_session.execute(
                select(BrowseConditions).where(
                    BrowseConditions.nct_id == nct_id,
                    BrowseConditions.mesh_type == 'mesh-list'
                )
            )).scalars().all()
            mesh_conditions = [r.mesh_term for r in browse_rows if r.mesh_term]

            # Get facility countries
            facility_rows = (await self.db_session.execute(
                select(Facilities.country).where(Facilities.nct_id == nct_id)
            )).all()
            countries = sorted(set(r.country for r in facility_rows if r.country))

            # ── Results data ────────────────────────────────────────────────

            # Participant flow narrative
            flow_rows = (await self.db_session.execute(
                select(ParticipantFlows).where(ParticipantFlows.nct_id == nct_id)
            )).scalars().all()
            participant_flow = None
            if flow_rows:
                f = flow_rows[0]
                participant_flow = {
                    'recruitment_details': f.recruitment_details,
                    'pre_assignment_details': f.pre_assignment_details,
                }

            # Result groups (for decoding arm codes in outcomes/events)
            result_group_rows = (await self.db_session.execute(
                select(ResultGroups).where(ResultGroups.nct_id == nct_id)
            )).scalars().all()
            result_group_map = {rg.ctgov_group_code: rg.title for rg in result_group_rows}

            # Outcome measures with their measurements nested
            result_outcome_rows = (await self.db_session.execute(
                select(OutcomeMeasures)
                .where(OutcomeMeasures.nct_id == nct_id)
                .order_by(OutcomeMeasures.outcome_type, OutcomeMeasures.id)
            )).scalars().all()

            outcome_ids = [o.id for o in result_outcome_rows]
            measurement_rows = []
            if outcome_ids:
                measurement_rows = (await self.db_session.execute(
                    select(OutcomeMeasurements)
                    .where(OutcomeMeasurements.outcome_id.in_(outcome_ids))
                )).scalars().all()

            measurements_by_outcome = {}
            for m in measurement_rows:
                measurements_by_outcome.setdefault(m.outcome_id, []).append(
                    _serialize_measurement(m, result_group_map)
                )

            analyses_by_outcome = {}
            if outcome_ids:
                analysis_rows = (await self.db_session.execute(
                    select(OutcomeAnalyses)
                    .where(OutcomeAnalyses.outcome_id.in_(outcome_ids))
                    .order_by(OutcomeAnalyses.outcome_id, OutcomeAnalyses.id)
                )).scalars().all()

                analysis_ids = [a.id for a in analysis_rows]
                analysis_group_rows = []
                if analysis_ids:
                    analysis_group_rows = (await self.db_session.execute(
                        select(OutcomeAnalysisGroups)
                        .where(OutcomeAnalysisGroups.outcome_analysis_id.in_(analysis_ids))
                    )).scalars().all()

                group_codes_by_analysis = {}
                for group in analysis_group_rows:
                    group_codes_by_analysis.setdefault(group.outcome_analysis_id, []).append(group.ctgov_group_code)

                for analysis in analysis_rows:
                    analyses_by_outcome.setdefault(analysis.outcome_id, []).append(
                        _serialize_analysis(
                            analysis,
                            group_codes_by_analysis.get(analysis.id, []),
                            result_group_map,
                        )
                    )

            outcome_measures = [
                {
                    'id': o.id,
                    'outcome_type': o.outcome_type,
                    'title': o.title,
                    'time_frame': o.time_frame,
                    'units': o.units,
                    'param_type': o.param_type,
                    'dispersion_type': o.dispersion_type,
                    'measurements': measurements_by_outcome.get(o.id, []),
                    'analyses': analyses_by_outcome.get(o.id, []),
                }
                for o in result_outcome_rows
            ]

            # Adverse events
            event_rows = (await self.db_session.execute(
                select(ReportedEvents)
                .where(ReportedEvents.nct_id == nct_id)
                .order_by(ReportedEvents.event_type, ReportedEvents.organ_system)
            )).scalars().all()

            reported_events = [
                {
                    'event_type': e.event_type,
                    'organ_system': e.organ_system,
                    'adverse_event_term': e.adverse_event_term,
                    'ctgov_group_code': e.ctgov_group_code,
                    'group_title': result_group_map.get(e.ctgov_group_code, e.ctgov_group_code),
                    'subjects_affected': e.subjects_affected,
                    'subjects_at_risk': e.subjects_at_risk,
                    'frequency_threshold': float(e.frequency_threshold) if e.frequency_threshold is not None else None,
                }
                for e in event_rows
            ]

            # Combine all data
            trial_data = {
                **studies,
                **eligibilities,
                **lead_sponsor,
                **collab_sponsors,
                **id_information,
                **conditions,
                **keywords,
                **interventions,
                **detailed_descriptions,
                **study_design,
                **design_outcomes,
                **design_groups,
                'mesh_conditions': mesh_conditions,
                'countries': countries,
                'sponsor_class': lead_sponsor_class,
                'participant_flow': participant_flow,
                'outcome_measures': outcome_measures,
                'reported_events': reported_events,
            }

            completion_date = trial_data.get('completion_date')
            trial_data['completion_year'] = completion_date.year if completion_date else None
            results_date = trial_data.get('results_first_submitted_date')
            trial_data['has_results'] = results_date is not None
            trial_data['results_first_submitted_date'] = results_date.isoformat() if results_date else None
            trial_data['phase_normalized'] = normalize_phase(trial_data.get('phase'))
            trial_data['is_pivotal'] = derive_is_pivotal(trial_data)

            return trial_data
            
        except Exception as e:
            logger.error(f"Error reading trial data for {nct_id}: {e}", exc_info=True)
            return None

    def format_trial_as_text(self, trial_data: Dict[str, Any], max_length: int = 30000) -> str:
        """
        Format trial data into structured text block for embedding.
        
        Creates a human-readable, search-optimized text representation of the trial.
        Only includes sections with actual data to improve semantic search quality.
        Sections are ordered by priority - most important first, longest (and less critical) last.
        If content exceeds max_length, it's truncated at section boundaries.
        
        Args:
            trial_data: Dictionary with trial data from read_trial_data()
            max_length: Maximum character length (default: 30000 for Bedrock Nova)
            
        Returns:
            Formatted text block with only populated fields, truncated if necessary
        """
        sections = []
        
        # Header
        nct_id = trial_data.get('nct_id')
        if nct_id:
            sections.append(f"=== CLINICAL TRIAL: {nct_id} ===\n")
        
        # Basic Information - only include if we have meaningful data
        basic_info = []
        brief_title = trial_data.get('brief_title')
        if brief_title:
            basic_info.append(f"Brief Title: {brief_title}")
        
        official_title = trial_data.get('official_title')
        if official_title:
            basic_info.append(f"Official Title: {official_title}")
        
        study_type = trial_data.get('study_type')
        if study_type:
            basic_info.append(f"Study Type: {study_type}")
        
        phase = trial_data.get('phase')
        if phase:
            basic_info.append(f"Phase: {phase}")
        
        overall_status = trial_data.get('overall_status')
        if overall_status:
            basic_info.append(f"Overall Status: {overall_status}")
        
        enrollment = trial_data.get('enrollment')
        if enrollment:
            enrollment_type = trial_data.get('enrollment_type')
            basic_info.append(f"Enrollment: {enrollment} {f'({enrollment_type})' if enrollment_type else ''}")
        
        if basic_info:
            sections.append("## BASIC INFORMATION")
            sections.extend(basic_info)
            sections.append("")
        
        # Sponsors - only include if we have sponsor data
        sponsor_info = []
        lead_sponsor = trial_data.get('lead_sponsor')
        if lead_sponsor:
            sponsor_info.append(f"Lead Sponsor: {lead_sponsor}")
        
        collab_sponsors = trial_data.get('collab_sponsors', [])
        if collab_sponsors:
            sponsor_info.append(f"Collaborators: {', '.join(collab_sponsors)}")
        
        if sponsor_info:
            sections.append("## SPONSORS")
            sections.extend(sponsor_info)
            sections.append("")
        
        # ID Information (other trial identifiers)
        id_information = trial_data.get('id_information', [])
        if id_information:
            id_lines = []
            for id_info in id_information:
                id_source = id_info.get('id_source')
                id_value = id_info.get('id_value')
                id_type = id_info.get('id_type')
                
                if id_value:  # Only include if there's an ID value
                    # Format: type (source): value OR type: value
                    if id_source and id_type:
                        id_lines.append(f"{id_type} ({id_source}): {id_value}")
                    elif id_type:
                        id_lines.append(f"{id_type}: {id_value}")
                    elif id_source:
                        id_lines.append(f"{id_source}: {id_value}")
                    else:
                        id_lines.append(f"{id_value}")
            
            if id_lines:
                sections.append("## OTHER TRIAL IDENTIFIERS")
                sections.extend(id_lines)
                sections.append("")
        
        # Conditions
        conditions = trial_data.get('conditions', [])
        if conditions:
            sections.append("## CONDITIONS")
            for condition in conditions:
                sections.append(f"- {condition}")
            sections.append("")
        
        # Interventions - only include interventions with meaningful data
        interventions = trial_data.get('interventions', [])
        if interventions:
            intervention_lines = []
            for intervention in interventions:
                interv_type = intervention.get('intervention_type')
                interv_name = intervention.get('intervention_name')
                interv_desc = intervention.get('intervention_description')
                
                # Only include intervention if it has at least type or name
                if interv_type or interv_name:
                    if interv_type:
                        intervention_lines.append(f"Type: {interv_type}")
                    if interv_name:
                        intervention_lines.append(f"Name: {interv_name}")
                    if interv_desc:
                        intervention_lines.append(f"Description: {interv_desc}")
                    intervention_lines.append("")
            
            if intervention_lines:
                sections.append("## INTERVENTIONS")
                sections.extend(intervention_lines)
        
        # Study Design - only include if we have design data
        study_design = trial_data.get('study_design', [])
        if study_design and len(study_design) > 0:
            design = study_design[0]
            design_lines = []
            
            if design.get('allocation'):
                design_lines.append(f"Allocation: {design.get('allocation')}")
            if design.get('intervention_model'):
                design_lines.append(f"Intervention Model: {design.get('intervention_model')}")
            if design.get('intervention_model_description'):
                design_lines.append(f"Model Description: {design.get('intervention_model_description')}")
            if design.get('observational_model'):
                design_lines.append(f"Observational Model: {design.get('observational_model')}")
            if design.get('primary_purpose'):
                design_lines.append(f"Primary Purpose: {design.get('primary_purpose')}")
            if design.get('time_perspective'):
                design_lines.append(f"Time Perspective: {design.get('time_perspective')}")
            if design.get('masking'):
                design_lines.append(f"Masking: {design.get('masking')}")
            if design.get('masking_description'):
                design_lines.append(f"Masking Description: {design.get('masking_description')}")
            
            if design_lines:
                sections.append("## STUDY DESIGN")
                sections.extend(design_lines)
                sections.append("")
        
        # Design Outcomes - only include outcomes with measure
        design_outcomes = trial_data.get('design_outcomes', [])
        if design_outcomes:
            outcome_lines = []
            for outcome in design_outcomes:
                outcome_measure = outcome.get('outcome_measure')
                if outcome_measure:  # Only include if there's a measure
                    outcome_type = outcome.get('outcome_type')
                    if outcome_type:
                        outcome_lines.append(f"\n{outcome_type.upper()} OUTCOME:")
                    outcome_lines.append(f"Measure: {outcome_measure}")
                    
                    if outcome.get('outcome_time_frame'):
                        outcome_lines.append(f"Time Frame: {outcome.get('outcome_time_frame')}")
                    if outcome.get('outcome_description'):
                        outcome_lines.append(f"Description: {outcome.get('outcome_description')}")
            
            if outcome_lines:
                sections.append("## OUTCOMES")
                sections.extend(outcome_lines)
                sections.append("")
        
        # Design Groups/Arms - only include groups with title
        design_groups = trial_data.get('design_groups', [])
        if design_groups:
            group_lines = []
            for group in design_groups:
                group_title = group.get('group_title')
                if group_title:  # Only include if there's a title
                    group_type = group.get('group_type', 'Group')
                    group_lines.append(f"\n{group_type.upper()}: {group_title}")
                    if group.get('group_description'):
                        group_lines.append(f"Description: {group.get('group_description')}")
            
            if group_lines:
                sections.append("## STUDY ARMS/GROUPS")
                sections.extend(group_lines)
                sections.append("")
        
        # Keywords (short, keep before long sections)
        keywords = trial_data.get('keywords', [])
        if keywords:
            sections.append("## KEYWORDS")
            sections.append(", ".join(keywords))
            sections.append("")
        
        # Demographics - moved before eligibility criteria (prioritize over long eligibility text)
        demographics = []
        gender = trial_data.get('gender')
        if gender:
            demographics.append(f"- Gender: {gender}")
        
        min_age = trial_data.get('minimum_age')
        if min_age:
            demographics.append(f"- Minimum Age: {min_age}")
        
        max_age = trial_data.get('maximum_age')
        if max_age:
            demographics.append(f"- Maximum Age: {max_age}")
        
        healthy_volunteers = trial_data.get('healthy_volunteers')
        if healthy_volunteers is not None:
            demographics.append(f"- Healthy Volunteers: {'Yes' if healthy_volunteers else 'No'}")
        
        if demographics:
            sections.append("## DEMOGRAPHICS")
            sections.extend(demographics)
            sections.append("")
        
        # === LOWER PRIORITY SECTIONS (Longest, truncate these first if needed) ===
        
        # Check current length before adding long sections
        current_text = "\n".join(sections)
        current_length = len(current_text)
        remaining_space = max_length - current_length - 200  # Reserve space for truncation message
        
        # Eligibility Criteria (can be very long)
        criteria = trial_data.get('criteria')
        if criteria and remaining_space > 500:
            # Truncate eligibility if needed
            if len(criteria) > remaining_space:
                criteria = criteria[:remaining_space] + "...\n[Eligibility criteria truncated]"
                sections.append("## ELIGIBILITY CRITERIA")
                sections.append(criteria)
                sections.append("")
                # Stop here - no room for detailed description
                sections.append("\n[Content truncated to fit embedding limits]")
                return "\n".join(sections)
            else:
                sections.append("## ELIGIBILITY CRITERIA")
                sections.append(criteria)
                sections.append("")
                remaining_space -= len(criteria) + 50
        
        # Detailed Description (often the longest section)
        detailed_description = trial_data.get('detailed_description')
        if detailed_description and remaining_space > 500:
            # Truncate detailed description if needed
            if len(detailed_description) > remaining_space:
                detailed_description = detailed_description[:remaining_space] + "...\n[Detailed description truncated]"
                sections.append("## DETAILED DESCRIPTION")
                sections.append(detailed_description)
                sections.append("")
                sections.append("\n[Content truncated to fit embedding limits]")
                return "\n".join(sections)
            else:
                sections.append("## DETAILED DESCRIPTION")
                sections.append(detailed_description)
                sections.append("")
        
        final_text = "\n".join(sections)
        
        # Final safety check - if still too long, hard truncate
        if len(final_text) > max_length:
            logger.warning(f"Trial text still exceeds max_length after section-level truncation. Hard truncating at {max_length} chars.")
            final_text = final_text[:max_length] + "\n[Content truncated to fit embedding limits]"
        
        return final_text

    async def read_bulk_trial_data(self, nct_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Read trial data for multiple NCT IDs in bulk.

        Executes 12 queries total (one per source table, using IN for all NCT IDs)
        instead of N × 12 sequential per-trial queries.

        Args:
            nct_ids: List of NCT IDs to fetch.

        Returns:
            Dict mapping nct_id → trial_data dict. NCT IDs absent from Studies are omitted.
        """
        if not nct_ids:
            return {}

        try:
            # ── Studies (determines which trials exist) ───────────────────────
            studies_rows = (await self.db_session.execute(
                select(Studies).where(Studies.nct_id.in_(nct_ids))
            )).scalars().all()

            found_nct_ids = {row.nct_id for row in studies_rows}
            if not found_nct_ids:
                return {}

            # ── All remaining tables — one query each ─────────────────────────
            elig_rows = (await self.db_session.execute(
                select(Eligibilities).where(Eligibilities.nct_id.in_(found_nct_ids))
            )).scalars().all()
            elig_by_nct = {r.nct_id: r for r in elig_rows}

            sponsor_rows = (await self.db_session.execute(
                select(Sponsors).where(Sponsors.nct_id.in_(found_nct_ids))
            )).scalars().all()
            sponsors_by_nct: Dict[str, Dict] = defaultdict(
                lambda: {'lead_sponsor': None, 'collab_sponsors': [], 'sponsor_class': None}
            )
            for s in sponsor_rows:
                if s.lead_or_collaborator == 'lead':
                    sponsors_by_nct[s.nct_id]['lead_sponsor'] = s.name
                    sponsors_by_nct[s.nct_id]['sponsor_class'] = normalize_sponsor_class(s.agency_class)
                else:
                    sponsors_by_nct[s.nct_id]['collab_sponsors'].append(s.name)

            id_info_rows = (await self.db_session.execute(
                select(IdInformation).where(IdInformation.nct_id.in_(found_nct_ids))
            )).scalars().all()
            id_info_by_nct: Dict[str, List] = defaultdict(list)
            for r in id_info_rows:
                id_info_by_nct[r.nct_id].append({
                    'id_source': r.id_source, 'id_value': r.id_value,
                    'id_type': r.id_type, 'id_type_description': r.id_type_description,
                })

            cond_rows = (await self.db_session.execute(
                select(Conditions).where(Conditions.nct_id.in_(found_nct_ids))
            )).scalars().all()
            cond_by_nct: Dict[str, List] = defaultdict(list)
            for r in cond_rows:
                cond_by_nct[r.nct_id].append(r.name)

            kw_rows = (await self.db_session.execute(
                select(Keywords).where(Keywords.nct_id.in_(found_nct_ids))
            )).scalars().all()
            kw_by_nct: Dict[str, List] = defaultdict(list)
            for r in kw_rows:
                kw_by_nct[r.nct_id].append(r.name)

            interv_rows = (await self.db_session.execute(
                select(Interventions).where(Interventions.nct_id.in_(found_nct_ids))
            )).scalars().all()
            interv_by_nct: Dict[str, List] = defaultdict(list)
            for r in interv_rows:
                interv_by_nct[r.nct_id].append({
                    'intervention_type': r.intervention_type,
                    'intervention_name': r.name,
                    'intervention_description': r.description,
                })

            detail_rows = (await self.db_session.execute(
                select(DetailedDescriptions).where(DetailedDescriptions.nct_id.in_(found_nct_ids))
            )).scalars().all()
            detail_by_nct = {r.nct_id: r.description for r in detail_rows}

            design_rows = (await self.db_session.execute(
                select(Designs).where(Designs.nct_id.in_(found_nct_ids))
            )).scalars().all()
            design_by_nct = {r.nct_id: r for r in design_rows}

            outcome_rows = (await self.db_session.execute(
                select(DesignOutcomes).where(DesignOutcomes.nct_id.in_(found_nct_ids))
            )).scalars().all()
            outcome_by_nct: Dict[str, List] = defaultdict(list)
            for r in outcome_rows:
                outcome_by_nct[r.nct_id].append({
                    'outcome_type': r.outcome_type, 'outcome_measure': r.measure,
                    'outcome_time_frame': r.time_frame, 'outcome_population': r.population,
                    'outcome_description': r.description,
                })

            group_rows = (await self.db_session.execute(
                select(DesignGroups).where(DesignGroups.nct_id.in_(found_nct_ids))
            )).scalars().all()
            group_by_nct: Dict[str, List] = defaultdict(list)
            for r in group_rows:
                group_by_nct[r.nct_id].append({
                    'group_type': r.group_type,
                    'group_title': r.title,
                    'group_description': r.description,
                })

            browse_rows = (await self.db_session.execute(
                select(BrowseConditions).where(
                    BrowseConditions.nct_id.in_(found_nct_ids),
                    BrowseConditions.mesh_type == 'mesh-list'
                )
            )).scalars().all()
            mesh_by_nct: Dict[str, List] = defaultdict(list)
            for r in browse_rows:
                if r.mesh_term:
                    mesh_by_nct[r.nct_id].append(r.mesh_term)

            facility_rows = (await self.db_session.execute(
                select(Facilities.nct_id, Facilities.country).where(
                    Facilities.nct_id.in_(found_nct_ids)
                )
            )).all()
            countries_by_nct: Dict[str, set] = defaultdict(set)
            for r in facility_rows:
                if r.country:
                    countries_by_nct[r.nct_id].add(r.country)

            # ── Results tables — batched one query each ───────────────────────

            # Participant flows
            flow_rows = (await self.db_session.execute(
                select(ParticipantFlows).where(ParticipantFlows.nct_id.in_(found_nct_ids))
            )).scalars().all()
            flows_by_nct = {}
            for f in flow_rows:
                flows_by_nct[f.nct_id] = {
                    'recruitment_details': f.recruitment_details,
                    'pre_assignment_details': f.pre_assignment_details,
                }

            # Result groups
            result_group_rows = (await self.db_session.execute(
                select(ResultGroups).where(ResultGroups.nct_id.in_(found_nct_ids))
            )).scalars().all()
            result_groups_by_nct: Dict[str, Dict] = {}
            for rg in result_group_rows:
                result_groups_by_nct.setdefault(rg.nct_id, {})[rg.ctgov_group_code] = rg.title

            # Outcome measures
            result_outcome_rows = (await self.db_session.execute(
                select(OutcomeMeasures)
                .where(OutcomeMeasures.nct_id.in_(found_nct_ids))
                .order_by(OutcomeMeasures.nct_id, OutcomeMeasures.outcome_type, OutcomeMeasures.id)
            )).scalars().all()
            outcomes_by_nct: Dict[str, List] = {}
            all_outcome_ids = []
            for o in result_outcome_rows:
                outcomes_by_nct.setdefault(o.nct_id, []).append(o)
                all_outcome_ids.append(o.id)

            # Outcome measurements (single query for all outcomes in the batch)
            bulk_measurements_by_outcome: Dict[int, List] = {}
            if all_outcome_ids:
                measurement_rows = (await self.db_session.execute(
                    select(OutcomeMeasurements)
                    .where(OutcomeMeasurements.outcome_id.in_(all_outcome_ids))
                )).scalars().all()
                for m in measurement_rows:
                    bulk_measurements_by_outcome.setdefault(m.outcome_id, []).append(m)

            # Outcome analyses and their analysis-group links
            bulk_analyses_by_outcome: Dict[int, List] = {}
            bulk_analysis_group_codes: Dict[int, List] = {}
            if all_outcome_ids:
                analysis_rows = (await self.db_session.execute(
                    select(OutcomeAnalyses)
                    .where(OutcomeAnalyses.outcome_id.in_(all_outcome_ids))
                    .order_by(OutcomeAnalyses.outcome_id, OutcomeAnalyses.id)
                )).scalars().all()
                analysis_ids = [a.id for a in analysis_rows]

                if analysis_ids:
                    analysis_group_rows = (await self.db_session.execute(
                        select(OutcomeAnalysisGroups)
                        .where(OutcomeAnalysisGroups.outcome_analysis_id.in_(analysis_ids))
                    )).scalars().all()
                    for group in analysis_group_rows:
                        bulk_analysis_group_codes.setdefault(group.outcome_analysis_id, []).append(group.ctgov_group_code)

                for analysis in analysis_rows:
                    bulk_analyses_by_outcome.setdefault(analysis.outcome_id, []).append(analysis)

            # Adverse events
            event_rows = (await self.db_session.execute(
                select(ReportedEvents)
                .where(ReportedEvents.nct_id.in_(found_nct_ids))
                .order_by(ReportedEvents.nct_id, ReportedEvents.event_type, ReportedEvents.organ_system)
            )).scalars().all()
            events_by_nct: Dict[str, List] = {}
            for e in event_rows:
                events_by_nct.setdefault(e.nct_id, []).append(e)

            # ── Assemble per-trial dicts ──────────────────────────────────────
            result: Dict[str, Dict[str, Any]] = {}
            for row in studies_rows:
                nct_id = row.nct_id
                elig = elig_by_nct.get(nct_id)
                sp = sponsors_by_nct.get(nct_id, {'lead_sponsor': None, 'collab_sponsors': [], 'sponsor_class': None})
                design = design_by_nct.get(nct_id)
                completion_date = row.completion_date
                results_date = row.results_first_submitted_date
                trial_data = {
                    'nct_id': row.nct_id,
                    'brief_title': row.brief_title,
                    'official_title': row.official_title,
                    'study_type': row.study_type,
                    'phase': row.phase,
                    'overall_status': row.overall_status,
                    'enrollment': row.enrollment,
                    'enrollment_type': row.enrollment_type,
                    'completion_date': completion_date,
                    'criteria': elig.criteria if elig else None,
                    'gender_based': elig.gender_based if elig else None,
                    'gender': elig.gender if elig else None,
                    'minimum_age': elig.minimum_age if elig else None,
                    'maximum_age': elig.maximum_age if elig else None,
                    'healthy_volunteers': elig.healthy_volunteers if elig else None,
                    'adult': elig.adult if elig else None,
                    'child': elig.child if elig else None,
                    'older_adult': elig.older_adult if elig else None,
                    'lead_sponsor': sp['lead_sponsor'],
                    'collab_sponsors': sp['collab_sponsors'],
                    'sponsor_class': sp['sponsor_class'],
                    'id_information': id_info_by_nct.get(nct_id, []),
                    'conditions': cond_by_nct.get(nct_id, []),
                    'keywords': kw_by_nct.get(nct_id, []),
                    'interventions': interv_by_nct.get(nct_id, []),
                    'detailed_description': detail_by_nct.get(nct_id),
                    'study_design': [{
                        'allocation': design.allocation,
                        'intervention_model': design.intervention_model,
                        'observational_model': design.observational_model,
                        'primary_purpose': design.primary_purpose,
                        'time_perspective': design.time_perspective,
                        'masking': design.masking,
                        'masking_description': design.masking_description,
                        'intervention_model_description': design.intervention_model_description,
                    }] if design else [],
                    'design_outcomes': outcome_by_nct.get(nct_id, []),
                    'design_groups': group_by_nct.get(nct_id, []),
                    'mesh_conditions': mesh_by_nct.get(nct_id, []),
                    'countries': sorted(countries_by_nct.get(nct_id, set())),
                    'completion_year': completion_date.year if completion_date else None,
                    'has_results': results_date is not None,
                    'results_first_submitted_date': results_date.isoformat() if results_date else None,
                }
                trial_data['phase_normalized'] = normalize_phase(trial_data.get('phase'))
                trial_data['is_pivotal'] = derive_is_pivotal(trial_data)

                # Results fields
                rg_map = result_groups_by_nct.get(nct_id, {})
                trial_data['participant_flow'] = flows_by_nct.get(nct_id)
                trial_data['outcome_measures'] = [
                    {
                        'id': o.id,
                        'outcome_type': o.outcome_type,
                        'title': o.title,
                        'time_frame': o.time_frame,
                        'units': o.units,
                        'param_type': o.param_type,
                        'dispersion_type': o.dispersion_type,
                        'measurements': [
                            _serialize_measurement(m, rg_map)
                            for m in bulk_measurements_by_outcome.get(o.id, [])
                        ],
                        'analyses': [
                            _serialize_analysis(
                                analysis,
                                bulk_analysis_group_codes.get(analysis.id, []),
                                rg_map,
                            )
                            for analysis in bulk_analyses_by_outcome.get(o.id, [])
                        ],
                    }
                    for o in outcomes_by_nct.get(nct_id, [])
                ]
                trial_data['reported_events'] = [
                    {
                        'event_type': e.event_type,
                        'organ_system': e.organ_system,
                        'adverse_event_term': e.adverse_event_term,
                        'ctgov_group_code': e.ctgov_group_code,
                        'group_title': rg_map.get(e.ctgov_group_code, e.ctgov_group_code),
                        'subjects_affected': e.subjects_affected,
                        'subjects_at_risk': e.subjects_at_risk,
                        'frequency_threshold': float(e.frequency_threshold) if e.frequency_threshold is not None else None,
                    }
                    for e in events_by_nct.get(nct_id, [])
                ]

                result[nct_id] = trial_data
            return result

        except Exception as e:
            logger.error(f"Error reading bulk trial data: {e}", exc_info=True)
            return {}

    async def read_and_format_trials(self, nct_ids: List[str]) -> Dict[str, str]:
        """
        Read and format multiple trials.
        
        Args:
            nct_ids: List of NCT IDs to process
            
        Returns:
            Dictionary mapping NCT ID to formatted text
        """
        formatted_trials = {}
        
        for nct_id in nct_ids:
            trial_data = await self.read_trial_data(nct_id)
            if trial_data:
                formatted_text = self.format_trial_as_text(trial_data)
                formatted_trials[nct_id] = formatted_text
            else:
                logger.warning(f"Skipping {nct_id} - data not available")
        
        return formatted_trials


if __name__ == "__main__":
    import asyncio
    from common.db.multi_db_session import get_multi_db_session
    
    async def test():
        # Test with a sample NCT ID
        async with get_multi_db_session("website") as db_m:
            reader = CTGovDataReader(db_m)
            
            # Read and format a trial
            nct_id = "NCT04280783"  # Example - replace with valid ID
            trial_data = await reader.read_trial_data(nct_id)
            
            if trial_data:
                formatted_text = reader.format_trial_as_text(trial_data)
                print("=== FORMATTED TRIAL TEXT ===")
                print(formatted_text[:1000])  # Print first 1000 chars
                print(f"\n...Total length: {len(formatted_text)} characters")
            else:
                print(f"Trial {nct_id} not found")
    
    asyncio.run(test())
