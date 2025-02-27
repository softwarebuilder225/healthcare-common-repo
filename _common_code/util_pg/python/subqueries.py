from sqlalchemy.future                  import select
from sqlalchemy                         import text, desc, func, delete, and_, update, or_, insert, exists, distinct, column

from sqlalchemy_models.smart_match      import SmartMatchRelevantInfo

from sqlalchemy_models.my_volunteers    import (MyVolunteersLabResults, MyVolunteersMedicalHistory, MyVolunteersPathologyReport, MyVolunteersMedications, MyVolunteersVitalSigns,
                                                MyVolunteersDiagnosis, MyVolunteersNotes, MyVolunteersProblems, MyVolunteersProcedures, MyVolunteersConditions)



clinical_notes_subquery = (
    select(
        MyVolunteersNotes.org_id,
        MyVolunteersNotes.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'clinical_notes_display_id' , MyVolunteersNotes.clinical_notes_display_id,
                'clinical_notes_date'       , MyVolunteersNotes.clinical_notes_date,
                'clinical_notes_text'       , MyVolunteersNotes.clinical_notes_text,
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
            func.array_agg(func.distinct(MyVolunteersNotes.clinical_notes_display_id)).label('relevant_notes')
        ).select_from(
            MyVolunteersNotes
        ).join(
            SmartMatchRelevantInfo,
            and_(
                SmartMatchRelevantInfo.org_id == MyVolunteersNotes.org_id,
                SmartMatchRelevantInfo.volunteer_id == MyVolunteersNotes.volunteer_id,
                SmartMatchRelevantInfo.relevant_info_display_id == MyVolunteersNotes.clinical_notes_display_id,
                SmartMatchRelevantInfo.nct_id == nct_id,
                SmartMatchRelevantInfo.eligibility_version_id == version_id,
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
                'lb_name'           , MyVolunteersLabResults.lb_name,
                'lb_start_date'     , func.to_char(MyVolunteersLabResults.lb_start_date, 'DD-Mon-YYYY'),
                'lb_result_value'   , MyVolunteersLabResults.lb_result_value,
                'lb_result_unit'    , MyVolunteersLabResults.lb_result_unit
            )
        ).label('lb_results')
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
                'mh_name',         MyVolunteersMedicalHistory.mh_name,
            )
        ).label('mh_results')
    )
    .group_by(MyVolunteersMedicalHistory.org_id, 
              MyVolunteersMedicalHistory.volunteer_id)
    .alias('mh_results_agg')
)

pathology_report_subquery = (
    select(
        MyVolunteersPathologyReport.org_id,
        MyVolunteersPathologyReport.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'par_name',         MyVolunteersPathologyReport.par_name,
            )
        ).label('par_results')
    )
    .group_by(MyVolunteersPathologyReport.org_id, 
              MyVolunteersPathologyReport.volunteer_id)
    .alias('par_results_agg')
)


diagnosis_query = text("""
    SELECT 
        t2.org_id,
        t2.volunteer_id,
        json_agg(
            json_build_object(
                'dig_type', t2.dig_type,
                'dig_name', t2.dig_names
            )
        ) as dig_results
    FROM (
        SELECT 
            org_id,
            volunteer_id,
            dig_type,
            array_agg(DISTINCT dig_name) as dig_names
        FROM kitsa.kitsa_my_volunteers_diagnosis
        GROUP BY org_id, volunteer_id, dig_type
    ) t2
    GROUP BY t2.org_id, t2.volunteer_id
""").columns(
    column('org_id'),
    column('volunteer_id'),
    column('dig_results')
)

diagnosis_subquery = select(
    diagnosis_query.c.org_id,
    diagnosis_query.c.volunteer_id,
    diagnosis_query.c.dig_results
).alias('dig_results_agg')


medications_subquery = (
    select(
        MyVolunteersMedications.org_id,
        MyVolunteersMedications.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'med_name', MyVolunteersMedications.med_name,
                'med_start_date', MyVolunteersMedications.med_start_date,
                'med_status', MyVolunteersMedications.med_status,
                'med_dosage', MyVolunteersMedications.med_dosage,
            )
        ).label('med_results')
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
                'vs_name'           , MyVolunteersVitalSigns.vs_name,
                'vs_start_date'     , func.to_char(MyVolunteersVitalSigns.vs_start_date, 'DD-Mon-YYYY'),
                'vs_result_value'   , MyVolunteersVitalSigns.vs_result_value,
                'vs_result_unit'    , MyVolunteersVitalSigns.vs_result_unit
                )
            ).label('vs_results')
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
                'con_name'      , MyVolunteersConditions.con_name,
                'con_start_date', MyVolunteersConditions.con_start_date,
                'con_status'    , MyVolunteersConditions.con_status,
                'con_type'      , MyVolunteersConditions.con_type,
            )
        ).label('con_results')
    )
    .group_by(MyVolunteersConditions.org_id, 
              MyVolunteersConditions.volunteer_id)
    .alias('con_results_agg')
)



procedures_subquery = (
    select(
        MyVolunteersProcedures.org_id,
        MyVolunteersProcedures.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'proc_name',         MyVolunteersProcedures.proc_name,
            )
        ).label('proc_results')
    )
    .group_by(MyVolunteersProcedures.org_id, 
              MyVolunteersProcedures.volunteer_id)
    .alias('proc_results_agg')
)


problems_subquery = (
    select(
        MyVolunteersProblems.org_id,
        MyVolunteersProblems.volunteer_id,
        func.json_agg(
            func.json_build_object(
                'prob_name',         MyVolunteersProblems.prob_name,
            )
        ).label('prob_results')
    )
    .group_by(MyVolunteersProblems.org_id, 
              MyVolunteersProblems.volunteer_id)
    .alias('prob_results_agg')
)
