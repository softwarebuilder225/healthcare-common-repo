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


## Subqueries for selecting only the most recent entries ##

# most recent distinct vital signs
ranked_vs_subquery = (
    select(
        MyVolunteersVitalSigns.org_id,
        MyVolunteersVitalSigns.volunteer_id,
        MyVolunteersVitalSigns.vs_name,
        MyVolunteersVitalSigns.vs_start_date,
        MyVolunteersVitalSigns.vs_result_value,
        MyVolunteersVitalSigns.vs_result_unit,
        MyVolunteersVitalSigns.vs_status,
        func.row_number().over(
            partition_by=[
                MyVolunteersVitalSigns.org_id,
                MyVolunteersVitalSigns.volunteer_id,
                MyVolunteersVitalSigns.vs_name
            ],
            order_by=[
                MyVolunteersVitalSigns.vs_start_date.is_(None),
                MyVolunteersVitalSigns.vs_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersVitalSigns.vs_name != '')
    .alias('ranked_vs')
)

vital_signs_subquery_most_recent = (
    select(
        ranked_vs_subquery.c.org_id,
        ranked_vs_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'vs_name', ranked_vs_subquery.c.vs_name,
                'vs_start_date', func.to_char(ranked_vs_subquery.c.vs_start_date, 'DD-Mon-YYYY'),
                'vs_result_value', ranked_vs_subquery.c.vs_result_value,
                'vs_result_unit', ranked_vs_subquery.c.vs_result_unit,
                'vs_status', ranked_vs_subquery.c.vs_status
            )
        ).label('vs_results')
    )
    .select_from(ranked_vs_subquery)
    .filter(ranked_vs_subquery.c.rn <= 2)
    .group_by(
        ranked_vs_subquery.c.org_id, 
        ranked_vs_subquery.c.volunteer_id
    )
    .alias('vs_results_agg')
)

# most recent distinct lab results
ranked_lb_subquery = (
    select(
        MyVolunteersLabResults.org_id,
        MyVolunteersLabResults.volunteer_id,
        MyVolunteersLabResults.lb_name,
        MyVolunteersLabResults.lb_start_date,
        MyVolunteersLabResults.lb_result_value,
        MyVolunteersLabResults.lb_result_unit,
        MyVolunteersLabResults.lb_status,
        func.row_number().over(
            partition_by=[
                MyVolunteersLabResults.org_id,
                MyVolunteersLabResults.volunteer_id,
                MyVolunteersLabResults.lb_name
            ],
            order_by=[
                MyVolunteersLabResults.lb_start_date.is_(None),
                MyVolunteersLabResults.lb_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersLabResults.lb_name != '')
    .alias('ranked_lb')
)

lab_results_subquery_most_recent = (
    select(
        ranked_lb_subquery.c.org_id,
        ranked_lb_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'lb_name', ranked_lb_subquery.c.lb_name,
                'lb_start_date', func.to_char(ranked_lb_subquery.c.lb_start_date, 'DD-Mon-YYYY'),
                'lb_result_value', ranked_lb_subquery.c.lb_result_value,
                'lb_result_unit', ranked_lb_subquery.c.lb_result_unit,
                'lb_status', ranked_lb_subquery.c.lb_status
            )
        ).label('lb_results')
    )
    .select_from(ranked_lb_subquery)
    .filter(ranked_lb_subquery.c.rn <= 2)
    .group_by(
        ranked_lb_subquery.c.org_id, 
        ranked_lb_subquery.c.volunteer_id
    )
    .alias('lb_results_agg')
)

# most recent distinct medications
ranked_med_subquery = (
    select(
        MyVolunteersMedications.org_id,
        MyVolunteersMedications.volunteer_id,
        MyVolunteersMedications.med_name,
        MyVolunteersMedications.med_start_date,
        MyVolunteersMedications.med_end_date,
        MyVolunteersMedications.med_dosage,
        MyVolunteersMedications.med_frequency,
        MyVolunteersMedications.med_route,
        MyVolunteersMedications.med_status,
        MyVolunteersMedications.med_reason,
        func.row_number().over(
            partition_by=[
                MyVolunteersMedications.org_id,
                MyVolunteersMedications.volunteer_id,
                MyVolunteersMedications.med_name
            ],
            order_by=[
                MyVolunteersMedications.med_start_date.is_(None),
                MyVolunteersMedications.med_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersMedications.med_name != '')
    .alias('ranked_med')
)

medications_subquery_most_recent = (
    select(
        ranked_med_subquery.c.org_id,
        ranked_med_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'med_name', ranked_med_subquery.c.med_name,
                'med_start_date', ranked_med_subquery.c.med_start_date,
                'med_end_date', ranked_med_subquery.c.med_end_date,
                'med_dosage', ranked_med_subquery.c.med_dosage,
                'med_frequency', ranked_med_subquery.c.med_frequency,
                'med_route', ranked_med_subquery.c.med_route,
                'med_status', ranked_med_subquery.c.med_status,
                'med_reason', ranked_med_subquery.c.med_reason
            )
        ).label('med_results')
    )
    .select_from(ranked_med_subquery)
    .filter(ranked_med_subquery.c.rn <= 2)
    .group_by(
        ranked_med_subquery.c.org_id, 
        ranked_med_subquery.c.volunteer_id
    )
    .alias('med_results_agg')
)

# most recent distinct conditions
ranked_condition_subquery = (
    select(
        MyVolunteersConditions.org_id,
        MyVolunteersConditions.volunteer_id,
        MyVolunteersConditions.condition_name,
        MyVolunteersConditions.condition_start_date,
        MyVolunteersConditions.condition_end_date,
        MyVolunteersConditions.condition_status,
        MyVolunteersConditions.condition_category,
        func.row_number().over(
            partition_by=[
                MyVolunteersConditions.org_id,
                MyVolunteersConditions.volunteer_id,
                MyVolunteersConditions.condition_name
            ],
            order_by=[
                MyVolunteersConditions.condition_start_date.is_(None),
                MyVolunteersConditions.condition_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersConditions.condition_name != '')
    .alias('ranked_condition')
)

conditions_subquery_most_recent = (
    select(
        ranked_condition_subquery.c.org_id,
        ranked_condition_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'condition_name', ranked_condition_subquery.c.condition_name,
                'condition_start_date', func.to_char(ranked_condition_subquery.c.condition_start_date, 'DD-Mon-YYYY'),
                'condition_end_date', func.to_char(ranked_condition_subquery.c.condition_end_date, 'DD-Mon-YYYY'),
                'condition_status', ranked_condition_subquery.c.condition_status,
                'condition_category', ranked_condition_subquery.c.condition_category
            )
        ).label('con_results')
    )
    .select_from(ranked_condition_subquery)
    .filter(ranked_condition_subquery.c.rn <= 2)
    .group_by(
        ranked_condition_subquery.c.org_id, 
        ranked_condition_subquery.c.volunteer_id
    )
    .alias('condition_results_agg')
)

# most recent distinct medical history results
ranked_mh_subquery = (
    select(
        MyVolunteersMedicalHistory.org_id,
        MyVolunteersMedicalHistory.volunteer_id,
        MyVolunteersMedicalHistory.mh_name,
        MyVolunteersMedicalHistory.mh_start_date,
        MyVolunteersMedicalHistory.mh_end_date,
        MyVolunteersMedicalHistory.mh_status,
        func.row_number().over(
            partition_by=[
                MyVolunteersMedicalHistory.org_id,
                MyVolunteersMedicalHistory.volunteer_id,
                MyVolunteersMedicalHistory.mh_name
            ],
            order_by=[
                MyVolunteersMedicalHistory.mh_start_date.is_(None),
                MyVolunteersMedicalHistory.mh_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersMedicalHistory.mh_name != '')
    .alias('ranked_mh')
)

# Then use the subquery in your main query
medical_history_subquery_most_recent = (
    select(
        ranked_mh_subquery.c.org_id,
        ranked_mh_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'mh_name', ranked_mh_subquery.c.mh_name,
                'mh_start_date', func.to_char(ranked_mh_subquery.c.mh_start_date, 'DD-Mon-YYYY'),
                'mh_end_date', func.to_char(ranked_mh_subquery.c.mh_end_date, 'DD-Mon-YYYY'),
                'mh_status', ranked_mh_subquery.c.mh_status
            )
        ).label('mh_results')
    )
    .select_from(ranked_mh_subquery)
    .filter(ranked_mh_subquery.c.rn <= 2)
    .group_by(
        ranked_mh_subquery.c.org_id, 
        ranked_mh_subquery.c.volunteer_id
    )
    .alias('mh_results_agg')
)

# most recent distinct diagnostic reports
ranked_diagnostic_subquery = (
    select(
        MyVolunteersDiagnosticReport.org_id,
        MyVolunteersDiagnosticReport.volunteer_id,
        MyVolunteersDiagnosticReport.report_name,
        MyVolunteersDiagnosticReport.report_start_date,
        MyVolunteersDiagnosticReport.report_end_date,
        MyVolunteersDiagnosticReport.report_status,
        func.row_number().over(
            partition_by=[
                MyVolunteersDiagnosticReport.org_id,
                MyVolunteersDiagnosticReport.volunteer_id,
                MyVolunteersDiagnosticReport.report_name
            ],
            order_by=[
                MyVolunteersDiagnosticReport.report_start_date.is_(None),
                MyVolunteersDiagnosticReport.report_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersDiagnosticReport.report_name != '')
    .alias('ranked_diagnostic')
)

diagnostic_report_subquery_most_recent = (
    select(
        ranked_diagnostic_subquery.c.org_id,
        ranked_diagnostic_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'report_name', ranked_diagnostic_subquery.c.report_name,
                'report_start_date', func.to_char(ranked_diagnostic_subquery.c.report_start_date, 'DD-Mon-YYYY'),
                'report_end_date', func.to_char(ranked_diagnostic_subquery.c.report_end_date, 'DD-Mon-YYYY'),
                'report_status', ranked_diagnostic_subquery.c.report_status
            )
        ).label('diagnostic_report_results')
    )
    .select_from(ranked_diagnostic_subquery)
    .filter(ranked_diagnostic_subquery.c.rn <= 2)
    .group_by(
        ranked_diagnostic_subquery.c.org_id, 
        ranked_diagnostic_subquery.c.volunteer_id
    )
    .alias('diagnostic_report_results_agg')
)


# most recent distinct procedures conducted on volunteers
ranked_proc_subquery = (
    select(
        MyVolunteersProcedures.org_id,
        MyVolunteersProcedures.volunteer_id,
        MyVolunteersProcedures.proc_name,
        MyVolunteersProcedures.proc_start_date,
        MyVolunteersProcedures.proc_end_date,
        MyVolunteersProcedures.proc_result_value,
        MyVolunteersProcedures.proc_result_unit,
        MyVolunteersProcedures.proc_status,
        func.row_number().over(
            partition_by=[
                MyVolunteersProcedures.org_id,
                MyVolunteersProcedures.volunteer_id,
                MyVolunteersProcedures.proc_name
            ],
            order_by=[
                MyVolunteersProcedures.proc_start_date.is_(None),
                MyVolunteersProcedures.proc_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersProcedures.proc_name != '')
    .alias('ranked_proc')
)


procedures_subquery_most_recent = (
    select(
        ranked_proc_subquery.c.org_id,
        ranked_proc_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'proc_name', ranked_proc_subquery.c.proc_name,
                'proc_start_date', func.to_char(ranked_proc_subquery.c.proc_start_date, 'DD-Mon-YYYY'),
                'proc_end_date', func.to_char(ranked_proc_subquery.c.proc_end_date, 'DD-Mon-YYYY'),
                'proc_result_value', ranked_proc_subquery.c.proc_result_value,
                'proc_result_unit', ranked_proc_subquery.c.proc_result_unit,
                'proc_status', ranked_proc_subquery.c.proc_status
            )
        ).label('proc_results')
    )
    .select_from(ranked_proc_subquery)
    .filter(ranked_proc_subquery.c.rn <= 2)
    .group_by(
        ranked_proc_subquery.c.org_id, 
        ranked_proc_subquery.c.volunteer_id
    )
    .alias('proc_results_agg')
)

# most recent distinct careplan details
ranked_care_plan_subquery = (
    select(
        MyVolunteersCarePlan.org_id,
        MyVolunteersCarePlan.volunteer_id,
        MyVolunteersCarePlan.care_plan_text,
        MyVolunteersCarePlan.created_date,
        MyVolunteersCarePlan.care_plan_status,
        MyVolunteersCarePlan.care_plan_intent,
        func.row_number().over(
            partition_by=[
                MyVolunteersCarePlan.org_id,
                MyVolunteersCarePlan.volunteer_id
            ],
            order_by=[
                MyVolunteersCarePlan.created_date.is_(None),
                MyVolunteersCarePlan.created_date.desc()]
        ).label('rn')
    )
    .alias('ranked_care_plan')
)

care_plan_subquery_most_recent = (
    select(
        ranked_care_plan_subquery.c.org_id,
        ranked_care_plan_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'care_plan_text', ranked_care_plan_subquery.c.care_plan_text,
                'created_date', func.to_char(ranked_care_plan_subquery.c.created_date, 'DD-Mon-YYYY'),
                'care_plan_status', ranked_care_plan_subquery.c.care_plan_status,
                'care_plan_intent', ranked_care_plan_subquery.c.care_plan_intent
            )
        ).label('care_plan_results')
    )
    .select_from(ranked_care_plan_subquery)
    .filter(ranked_care_plan_subquery.c.rn <= 2)
    .group_by(
        ranked_care_plan_subquery.c.org_id, 
        ranked_care_plan_subquery.c.volunteer_id
    )
    .alias('care_plan_results_agg')
)

# most recent distinct allergy details
ranked_allergy_subquery = (
    select(
        MyVolunteersAllergyIntolerance.org_id,
        MyVolunteersAllergyIntolerance.volunteer_id,
        MyVolunteersAllergyIntolerance.alrgint_name,
        MyVolunteersAllergyIntolerance.alrgint_reaction,
        MyVolunteersAllergyIntolerance.alrgint_start_date,
        MyVolunteersAllergyIntolerance.alrgint_end_date,
        MyVolunteersAllergyIntolerance.alrgint_status,
        func.row_number().over(
            partition_by=[
                MyVolunteersAllergyIntolerance.org_id,
                MyVolunteersAllergyIntolerance.volunteer_id,
                MyVolunteersAllergyIntolerance.alrgint_name
            ],
            order_by=[
                MyVolunteersAllergyIntolerance.alrgint_start_date.is_(None),
                MyVolunteersAllergyIntolerance.alrgint_start_date.desc()]
        ).label('rn')
    )
    .filter(MyVolunteersAllergyIntolerance.alrgint_name != '')
    .alias('ranked_allergy')
)

allergy_intolerance_subquery_most_recent = (
    select(
        ranked_allergy_subquery.c.org_id,
        ranked_allergy_subquery.c.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'alrgint_name', ranked_allergy_subquery.c.alrgint_name,
                'alrgint_reaction', ranked_allergy_subquery.c.alrgint_reaction,
                'alrgint_start_date', func.to_char(ranked_allergy_subquery.c.alrgint_start_date, 'DD-Mon-YYYY'),
                'alrgint_end_date', func.to_char(ranked_allergy_subquery.c.alrgint_end_date, 'DD-Mon-YYYY'),
                'alrgint_status', ranked_allergy_subquery.c.alrgint_status
            )
        ).label('allergy_intolerance_results')
    )
    .select_from(ranked_allergy_subquery)
    .filter(ranked_allergy_subquery.c.rn <= 2)
    .group_by(
        ranked_allergy_subquery.c.org_id, 
        ranked_allergy_subquery.c.volunteer_id
    )
    .alias('allergy_intolerance_results_agg')
)