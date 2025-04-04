from sqlalchemy.future                  import select
from sqlalchemy                         import text, desc, func, delete, and_, update, or_, insert, exists, distinct, column

from sqlalchemy_models.smart_match      import SmartMatchRelevantInfo

from sqlalchemy_models.my_volunteers    import (MyVolunteersCarePlan, MyVolunteersConditions, MyVolunteersDiagnosticReport, MyVolunteersDocumentReference, MyVolunteersMedications,
                                                MyVolunteersVitalSigns, MyVolunteersLabResults, MyVolunteersNotes, MyVolunteersProcedures, MyVolunteersMedicalHistory, MyVolunteersAllergyIntolerance)


allergy_intolerance_subquery = (
    select(
        MyVolunteersAllergyIntolerance.org_id,
        MyVolunteersAllergyIntolerance.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'alrgint_name'                  , MyVolunteersAllergyIntolerance.alrgint_name,
                'alrgint_reaction'              , MyVolunteersAllergyIntolerance.alrgint_reaction,
                'alrgint_start_date'            , func.to_char(MyVolunteersAllergyIntolerance.alrgint_start_date, 'DD-Mon-YYYY'),
                'alrgint_end_date'              , func.to_char(MyVolunteersAllergyIntolerance.alrgint_end_date, 'DD-Mon-YYYY'),
                'alrgint_status'                , MyVolunteersAllergyIntolerance.alrgint_status,
            )
        ).label('allergy_intolerance_results')
    )
    .group_by(MyVolunteersAllergyIntolerance.org_id, 
              MyVolunteersAllergyIntolerance.volunteer_id)
    .alias('allergy_intolerance_results_agg')
)


document_reference_subquery = (
    select(
        MyVolunteersDocumentReference.org_id,
        MyVolunteersDocumentReference.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'doc_content'               , MyVolunteersDocumentReference.doc_content,
                'doc_start_date'            , func.to_char(MyVolunteersDocumentReference.doc_start_date, 'DD-Mon-YYYY'),
                'doc_end_date'              , func.to_char(MyVolunteersDocumentReference.doc_end_date, 'DD-Mon-YYYY'),
                'doc_status'                , MyVolunteersDocumentReference.doc_status,
            )
        ).label('document_reference_results')
    )
    .group_by(MyVolunteersDocumentReference.org_id, 
              MyVolunteersDocumentReference.volunteer_id)
    .alias('document_reference_results_agg')
)


diagnostic_report_subquery = (
    select(
        MyVolunteersDiagnosticReport.org_id,
        MyVolunteersDiagnosticReport.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'report_name'               , MyVolunteersDiagnosticReport.report_name,
                'report_start_date'         , func.to_char(MyVolunteersDiagnosticReport.report_start_date, 'DD-Mon-YYYY'),
                'report_end_date'           , func.to_char(MyVolunteersDiagnosticReport.report_end_date, 'DD-Mon-YYYY'),
                'report_status'             , MyVolunteersDiagnosticReport.report_status,
            )
        ).label('diagnostic_report_results')
    )
    .group_by(MyVolunteersDiagnosticReport.org_id, 
              MyVolunteersDiagnosticReport.volunteer_id)
    .alias('diagnostic_report_results_agg')
)

care_plan_subquery = (
    select(
        MyVolunteersCarePlan.org_id,
        MyVolunteersCarePlan.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'care_plan_text'            , MyVolunteersCarePlan.care_plan_text,
                'created_date'              , func.to_char(MyVolunteersCarePlan.created_date, 'DD-Mon-YYYY'),
                'care_plan_status'          , MyVolunteersCarePlan.care_plan_status,
                'care_plan_intent'          , MyVolunteersCarePlan.care_plan_intent,
            )
        ).label('care_plan_results')
    )
    .group_by(MyVolunteersCarePlan.org_id, 
              MyVolunteersCarePlan.volunteer_id)
    .alias('care_plan_results_agg')
)


clinical_notes_subquery = (
    select(
        MyVolunteersNotes.org_id,
        MyVolunteersNotes.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'clinical_notes_internal_id'    , MyVolunteersNotes.internal_id,
                'clinical_notes_date'           , MyVolunteersNotes.clinical_notes_date,
                'clinical_notes_text'           , MyVolunteersNotes.clinical_notes_text,
            )
        ).label('clinical_notes')
    )
    .group_by(MyVolunteersNotes.org_id, 
              MyVolunteersNotes.volunteer_id)
    .alias('clinical_notes_agg')
)


def relevant_notes_subquery(nct_id, version_id, criteria_type, criteria_id):
    return (
        select(
            MyVolunteersNotes.org_id,
            MyVolunteersNotes.volunteer_id,
            func.array_agg(func.distinct(MyVolunteersNotes.internal_id)).label('relevant_notes')
        ).select_from(
            MyVolunteersNotes
        ).join(
            SmartMatchRelevantInfo,
            and_(
                SmartMatchRelevantInfo.org_id == MyVolunteersNotes.org_id,
                SmartMatchRelevantInfo.volunteer_id == MyVolunteersNotes.volunteer_id,
                SmartMatchRelevantInfo.relevant_info_display_id == MyVolunteersNotes.internal_id,
                SmartMatchRelevantInfo.nct_id == nct_id,
                SmartMatchRelevantInfo.version_id == version_id,
                SmartMatchRelevantInfo.criteria_type == criteria_type,
                SmartMatchRelevantInfo.criteria_id == criteria_id,
                SmartMatchRelevantInfo.relevant_info_type == 'notes'
            )
        ).group_by(
            MyVolunteersNotes.org_id,
            MyVolunteersNotes.volunteer_id
        ).alias('relevant_notes_subquery')
    )


lab_results_subquery = (
    select(
        MyVolunteersLabResults.org_id,
        MyVolunteersLabResults.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'lb_name'                   , MyVolunteersLabResults.lb_name,
                'lb_start_date'             , func.to_char(MyVolunteersLabResults.lb_start_date, 'DD-Mon-YYYY'),
                'lb_result_value'           , MyVolunteersLabResults.lb_result_value,
                'lb_result_unit'            , MyVolunteersLabResults.lb_result_unit,
                'lb_status'                 , MyVolunteersLabResults.lb_status
            )
        ).label('lb_results')
    )
    .filter(
       MyVolunteersLabResults.lb_name != '',
    )
    .group_by(MyVolunteersLabResults.org_id, 
              MyVolunteersLabResults.volunteer_id)
    .alias('lb_results_agg')
)


medical_history_subquery = (
    select(
        MyVolunteersMedicalHistory.org_id,
        MyVolunteersMedicalHistory.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'mh_name'                   , MyVolunteersMedicalHistory.mh_name,
                'mh_start_date'             , func.to_char(MyVolunteersMedicalHistory.mh_start_date, 'DD-Mon-YYYY'),
                'mh_end_date'               , func.to_char(MyVolunteersMedicalHistory.mh_end_date, 'DD-Mon-YYYY'),
                'mh_status'                 , MyVolunteersMedicalHistory.mh_status,
            )
        ).label('mh_results')
    )
    .filter(
       MyVolunteersMedicalHistory.mh_name != '',
    )
    .group_by(MyVolunteersMedicalHistory.org_id, 
              MyVolunteersMedicalHistory.volunteer_id)
    .alias('mh_results_agg')
)

# diagnosis_query = text("""
#     SELECT 
#         t2.org_id,
#         t2.volunteer_id,
#         json_agg(
#             json_build_object(
#                 'dig_type', t2.dig_type,
#                 'dig_name', t2.dig_names
#             )
#         ) as dig_results
#     FROM (
#         SELECT 
#             org_id,
#             volunteer_id,
#             dig_type,
#             array_agg(DISTINCT dig_name) as dig_names
#         FROM kitsa.kitsa_my_volunteers_diagnosis
#         GROUP BY org_id, volunteer_id, dig_type
#     ) t2
#     GROUP BY t2.org_id, t2.volunteer_id
# """).columns(
#     column('org_id'),
#     column('volunteer_id'),
#     column('dig_results')
# )

# diagnosis_subquery = select(
#     diagnosis_query.c.org_id,
#     diagnosis_query.c.volunteer_id,
#     diagnosis_query.c.dig_results
# ).alias('dig_results_agg')


medications_subquery = (
    select(
        MyVolunteersMedications.org_id,
        MyVolunteersMedications.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'med_name'                  , MyVolunteersMedications.med_name,
                'med_start_date'            , MyVolunteersMedications.med_start_date,
                'med_end_date'              , MyVolunteersMedications.med_end_date,
                'med_dosage'                , MyVolunteersMedications.med_dosage,
                'med_frequency'             , MyVolunteersMedications.med_frequency,
                'med_route'                 , MyVolunteersMedications.med_route,
                'med_status'                , MyVolunteersMedications.med_status,
                'med_reason'                , MyVolunteersMedications.med_reason,
            )
        ).label('med_results')
    )
    .filter(
       MyVolunteersMedications.med_name != '',
    )
    .group_by(MyVolunteersMedications.org_id, 
              MyVolunteersMedications.volunteer_id)
    .alias('med_results_agg')
)


vital_signs_subquery = (
    select(
        MyVolunteersVitalSigns.org_id,
        MyVolunteersVitalSigns.volunteer_id,

        func.json_agg(
            func.json_build_object(
                'vs_name'                   , MyVolunteersVitalSigns.vs_name,
                'vs_start_date'             , func.to_char(MyVolunteersVitalSigns.vs_start_date, 'DD-Mon-YYYY'),
                'vs_result_value'           , MyVolunteersVitalSigns.vs_result_value,
                'vs_result_unit'            , MyVolunteersVitalSigns.vs_result_unit,
                'vs_status'                 , MyVolunteersVitalSigns.vs_status
                )
            ).label('vs_results')
    )
    .filter(
       MyVolunteersVitalSigns.vs_name != '',
    )
    .group_by(MyVolunteersVitalSigns.org_id, 
              MyVolunteersVitalSigns.volunteer_id)
    .alias('vs_results_agg')
)


conditions_subquery = (
    select(
        MyVolunteersConditions.org_id,
        MyVolunteersConditions.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'condition_name'            , MyVolunteersConditions.condition_name,
                'condition_start_date'      , func.to_char(MyVolunteersConditions.condition_start_date, 'DD-Mon-YYYY'),
                'condition_end_date'        , func.to_char(MyVolunteersConditions.condition_end_date, 'DD-Mon-YYYY'),
                'condition_status'          , MyVolunteersConditions.condition_status,
                'condition_category'        , MyVolunteersConditions.condition_category,
            )
        ).label('con_results')
    )
    .filter(
       MyVolunteersConditions.condition_name != '',
    )
    .group_by(MyVolunteersConditions.org_id, 
              MyVolunteersConditions.volunteer_id)
    .alias('condition_results_agg')
)


procedures_subquery = (
    select(
        MyVolunteersProcedures.org_id,
        MyVolunteersProcedures.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'proc_name'                 , MyVolunteersProcedures.proc_name,
                'proc_start_date'           , func.to_char(MyVolunteersProcedures.proc_start_date, 'DD-Mon-YYYY'),
                'proc_end_date'             , func.to_char(MyVolunteersProcedures.proc_end_date, 'DD-Mon-YYYY'),
                'proc_result_value'         , MyVolunteersProcedures.proc_result_value,
                'proc_result_unit'          , MyVolunteersProcedures.proc_result_unit,
                'proc_status'               , MyVolunteersProcedures.proc_status
            )
        ).label('proc_results')
    )
    .filter(
       MyVolunteersProcedures.proc_name != '',
    )
    .group_by(MyVolunteersProcedures.org_id, 
              MyVolunteersProcedures.volunteer_id)
    .alias('proc_results_agg')
)