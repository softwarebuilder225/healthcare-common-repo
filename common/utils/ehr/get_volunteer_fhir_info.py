import base64

from datetime                           import date, datetime
from typing                             import Any, Dict

from sqlalchemy.future                  import select
from sqlalchemy                         import and_, desc


from sqlalchemy_models.fhir import (
    KitsaFhirMedication, KitsaFhirMedicationRequest, KitsaFhirCondition, KitsaFhirObservationVitalSign, KitsaFhirCarePlan,
    KitsaFhirDiagnosticReport, KitsaFhirDocumentReference, KitsaFhirMedicationAdministration, KitsaFhirObservationLabResult,
    KitsaFhirPatientProcedure, KitsaFhirAllergyIntolerance,
)



def get_medications(session, org_id: str, volunteer_id: str) -> list[dict]:
    medication_result = session.execute(
        select(
            KitsaFhirMedication.source_id,
            KitsaFhirMedication.code_coding
        ).where(
            KitsaFhirMedication.volunteer_id==volunteer_id,
            KitsaFhirMedication.org_id == org_id
        )
    )
    medications = medication_result.fetchall()
    medications_dict = dict([(
        item.source_id, {
            'medication_code': item.code_coding[0].get('code'),
            'medication_name': item.code_coding[0].get('display')
        }) for item in medications])

    medication_request_result = session.execute(
        select(
            KitsaFhirMedicationRequest.requester_reference,
            KitsaFhirMedicationRequest.medication_reference_reference,
            KitsaFhirMedicationRequest.authored_on,
            KitsaFhirMedicationRequest.dosage_instruction,
            KitsaFhirMedicationRequest.source_id,
            KitsaFhirMedicationRequest.status,
        ).where(
            KitsaFhirMedicationRequest.volunteer_id==volunteer_id,
            KitsaFhirMedicationRequest.org_id == org_id
        ).order_by(
            desc(KitsaFhirMedicationRequest.authored_on)
        )
    )
    medication_requests = medication_request_result.fetchall()

    return [{
        'requester': item.requester_reference,
        'authored_on': item.authored_on.strftime('%Y-%m-%d %H:%M:%S') if item.authored_on else None,
        'dosage_instruction': item.dosage_instruction,
        'source_id': item.source_id,
        'status': item.status,
        **medications_dict.get(item.medication_reference_reference.split('/')[1], {}),
    } for item in medication_requests]


def get_medication_administration(session, org_id: str, volunteer_id: str) -> list[dict]:
    conditions_result = session.execute(
        select(
            KitsaFhirMedicationAdministration.medication,
            KitsaFhirMedicationAdministration.dosage,
            KitsaFhirMedicationAdministration.recorded,
            KitsaFhirMedicationAdministration.occurrence_date_time,
            KitsaFhirMedicationAdministration.other_info,
        ).where(
            KitsaFhirMedicationAdministration.volunteer_id==volunteer_id,
            KitsaFhirMedicationAdministration.org_id == org_id
        ).order_by(
            desc(KitsaFhirMedicationAdministration.recorded)
        )
    )
    conditions = conditions_result.fetchall()

    return [{
        'medication': item.medication,
        'dosage': item.dosage,
        'recorded': item.recorded.strftime('%Y-%m-%d')
            if isinstance(item.recorded, (date, datetime)) else None,
        'occurrence_date_time': item.occurrence_date_time.strftime('%Y-%m-%d')
            if isinstance(item.occurrence_date_time, (date, datetime)) else None,
        'other_info': item.other_info,

    } for item in conditions]


def get_conditions(session, org_id: str, volunteer_id: str) -> list[dict]:
    conditions_result = session.execute(
        select(
            KitsaFhirCondition.code_coding,
            KitsaFhirCondition.verification_status_coding,
            KitsaFhirCondition.recorded_date,
            KitsaFhirCondition.encounter_reference,
            KitsaFhirCondition.source_id,
            KitsaFhirCondition.category,
            KitsaFhirCondition.clinical_status_coding,
            KitsaFhirCondition.onset_date_time,
        ).where(
            KitsaFhirCondition.volunteer_id==volunteer_id,
            KitsaFhirCondition.org_id == org_id
        ).order_by(
            desc(KitsaFhirCondition.recorded_date)
        )
    )
    conditions = conditions_result.fetchall()

    return [{
        'code_coding'                   : '\n'.join([it.get('display') for it in item.code_coding]),
        'verification_status_coding'    : ', '.join([it.get('code') for it in item.verification_status_coding]),
        'recorded_date'                 : item.recorded_date.strftime('%Y-%m-%d') if item.recorded_date else None,
        'source_id'                     : item.source_id,
        'category'                      : ', '.join(coding.get('display', '') for coding in getattr(item, 'coding', [])),
        'clinical_status_coding'        : ', '.join([it.get('code') for it in item.clinical_status_coding]),
        'onset_date_time'               : item.onset_date_time.strftime('%Y-%m-%d') if item.onset_date_time else None,

    } for item in conditions]




def get_observations_vs(session, org_id: str, volunteer_id: str, diagnostic_report_dict: Dict[str, str] = {}) -> list[dict]:
    observations_result = session.execute(
        select(
            KitsaFhirObservationVitalSign.component,
            KitsaFhirObservationVitalSign.code_coding,
            KitsaFhirObservationVitalSign.effective_date_time,
            KitsaFhirObservationVitalSign.source_id,
            KitsaFhirObservationVitalSign.category,
            KitsaFhirObservationVitalSign.status,
            KitsaFhirObservationVitalSign.value_quantity_unit,
            KitsaFhirObservationVitalSign.value_quantity_code,
            KitsaFhirObservationVitalSign.value_quantity_value,
        ).where(
            KitsaFhirObservationVitalSign.volunteer_id==volunteer_id,
            KitsaFhirObservationVitalSign.org_id == org_id
        ).order_by(
            desc(KitsaFhirObservationVitalSign.effective_date_time)
        )
    )
    observations = observations_result.fetchall()

    return [{
        'doc_reference': diagnostic_report_dict.get(item.source_id),
        'component': item.component,
        'code_coding': ','.join([it.get('display') for it in item.code_coding if it.get('display')]) if item.code_coding else '',
        'effective_date_time': item.effective_date_time.strftime('%Y-%m-%d') if item.effective_date_time else None,
        'source_id': item.source_id,
        'category': ','.join([it.get('coding', [{}])[0].get('code') for it in item.category]),
        'status': item.status,
        'value_quantity_unit': item.value_quantity_unit,
        'value_quantity_code': item.value_quantity_code,
        'value_quantity_value': item.value_quantity_value,
    } for item in observations]



def get_observations_lb(session, org_id: str, volunteer_id: str, diagnostic_report_dict: Dict[str, str] = {}) -> list[dict]:
    observations_result = session.execute(
        select(
            KitsaFhirObservationLabResult.component,
            KitsaFhirObservationLabResult.code_coding,
            KitsaFhirObservationLabResult.effective_date_time,
            KitsaFhirObservationLabResult.source_id,
            KitsaFhirObservationLabResult.category,
            KitsaFhirObservationLabResult.status,
            KitsaFhirObservationLabResult.value_quantity_unit,
            KitsaFhirObservationLabResult.value_quantity_code,
            KitsaFhirObservationLabResult.value_quantity_value,
        ).where(
            KitsaFhirObservationLabResult.volunteer_id==volunteer_id,
            KitsaFhirObservationLabResult.org_id == org_id
        ).order_by(
            desc(KitsaFhirObservationLabResult.effective_date_time)
        )
    )
    observations = observations_result.fetchall()

    return [{
        'doc_reference': diagnostic_report_dict.get(item.source_id),
        'component': item.component,
        'code_coding': ','.join([it.get('display') for it in item.code_coding if it.get('display')]) if item.code_coding else '',
        'effective_date_time': item.effective_date_time.strftime('%Y-%m-%d') if item.effective_date_time else None,
        'source_id': item.source_id,
        'category': ','.join([it.get('coding', [{}])[0].get('code') for it in item.category]),
        'status': item.status,
        'value_quantity_unit': item.value_quantity_unit,
        'value_quantity_code': item.value_quantity_code,
        'value_quantity_value': item.value_quantity_value,
    } for item in observations]



def get_care_plans(session, org_id: str, volunteer_id: str) -> list[dict]:
    care_plan_result = session.execute(
        select(
            KitsaFhirCarePlan.created,
            KitsaFhirCarePlan.source_id,
            KitsaFhirCarePlan.text_div,
            KitsaFhirCarePlan.text_status,
            KitsaFhirCarePlan.category_coding_code,
            KitsaFhirCarePlan.intent,
            KitsaFhirCarePlan.status,
        ).where(
            KitsaFhirCarePlan.volunteer_id==volunteer_id,
            KitsaFhirCarePlan.org_id == org_id
        ).order_by(
            desc(KitsaFhirCarePlan.created)
        )
    )
    care_plans = care_plan_result.fetchall()

    return [{
        'created': item.created.strftime('%Y-%m-%d %H:%M:%S'),
        'source_id': item.source_id,
        'text_div': item.text_div,
        'text_status': item.text_status,
        'category_coding_code': ','.join(item.category_coding_code) if item.category_coding_code else '',
        'intent': item.intent,
        'status': item.status,
    } for item in care_plans]



def get_diagnostic_reports(session, org_id: str, volunteer_id: str) -> list[dict]:
    diagnostic_reports_result = session.execute(
        select(
            KitsaFhirDiagnosticReport.result,
            KitsaFhirDiagnosticReport.code_text,
            KitsaFhirDiagnosticReport.effective_date_time,
            KitsaFhirDiagnosticReport.source_id,
            KitsaFhirDiagnosticReport.encounter_reference,
            KitsaFhirDiagnosticReport.category,
            KitsaFhirDiagnosticReport.issued,
            KitsaFhirDiagnosticReport.status,
        ).where(
            KitsaFhirDiagnosticReport.volunteer_id==volunteer_id,
            KitsaFhirDiagnosticReport.org_id == org_id
        ).order_by(
            desc(KitsaFhirDiagnosticReport.issued)
        )
    )
    diagnostic_reports = diagnostic_reports_result.fetchall()

    return [{
        'result': item.result,
        'code_text': item.code_text,
        'effective_date_time': item.effective_date_time.strftime('%Y-%m-%d %H:%M:%S') if item.effective_date_time else None,
        'source_id': item.source_id,
        'category':item.category,
        'issued': item.issued.strftime('%Y-%m-%d %H:%M:%S') if item.issued else None,
        'status': item.status,
    } for item in diagnostic_reports]


def get_document_references(session, org_id: str, volunteer_id: str) -> list[dict]:
    doc_reference_result = session.execute(
        select(
            KitsaFhirDocumentReference.date,
            KitsaFhirDocumentReference.type_coding,
            KitsaFhirDocumentReference.content,
            KitsaFhirDocumentReference.source_id,
            KitsaFhirDocumentReference.context_period_start,
            KitsaFhirDocumentReference.context_period_end,
            KitsaFhirDocumentReference.category,
            KitsaFhirDocumentReference.status,
        ).where(
            KitsaFhirDocumentReference.volunteer_id==volunteer_id,
            KitsaFhirDocumentReference.org_id == org_id
        ).order_by(
            desc(KitsaFhirDocumentReference.date)
        )
    )
    doc_references = doc_reference_result.fetchall()

    return [{
        # 'content': item.content,
        'date': item.date.strftime('%Y-%m-%d %H:%M:%S') if item.date else None,
        'type_coding': ','.join([it.get('display') for it in item.type_coding]),
        'data': ','.join([base64.b64decode(base64.b64decode(it.get('attachment', {}).get('data'))).decode() for it in item.content]),
        'source_id': item.source_id,
        'context_period_start': item.context_period_start.strftime('%Y-%m-%d %H:%M:%S') if item.context_period_start else None,
        'context_period_end': item.context_period_end.strftime('%Y-%m-%d %H:%M:%S') if item.context_period_end else None,
        'category': item.category,
        'status': item.status,
    } for item in doc_references]


def get_patient_procedure(session, org_id: str, volunteer_id: str):
    procedure_result = session.execute(
        select(
            KitsaFhirPatientProcedure.status,
            KitsaFhirPatientProcedure.code_coding,
            KitsaFhirPatientProcedure.code_text,
            KitsaFhirPatientProcedure.subject_reference,
            KitsaFhirPatientProcedure.subject_display,
            KitsaFhirPatientProcedure.performed_date_time,
            KitsaFhirPatientProcedure.other_info,
        ).where(
            KitsaFhirPatientProcedure.volunteer_id==volunteer_id,
            KitsaFhirPatientProcedure.org_id == org_id
        ).order_by(
            desc(KitsaFhirPatientProcedure.performed_date_time)
        )
    )
    procedures = procedure_result.fetchall()

    return [{
        'status': item.status,
        'code_coding': item.code_coding,
        'code_text': item.code_text,
        'subject_reference': item.subject_reference,
        'subject_display': item.subject_display,
        'performed_date_time': item.performed_date_time,
        'other_info': item.other_info,
    } for item in procedures]


def get_allergy_intolerance(session, org_id: str, volunteer_id: str):
    procedure_result = session.execute(
        select(
            KitsaFhirAllergyIntolerance.clinical_status_coding,
            KitsaFhirAllergyIntolerance.verification_status_coding,
            KitsaFhirAllergyIntolerance.code_coding,
            KitsaFhirAllergyIntolerance.code_text,
            KitsaFhirAllergyIntolerance.patient_reference,
            KitsaFhirAllergyIntolerance.patient_display,
            KitsaFhirAllergyIntolerance.reaction,
            KitsaFhirAllergyIntolerance.source_id,
            KitsaFhirAllergyIntolerance.category,
            KitsaFhirAllergyIntolerance.criticality,
            KitsaFhirAllergyIntolerance.recorded_date,
            KitsaFhirAllergyIntolerance.onset_date_time,
            KitsaFhirAllergyIntolerance.last_occurrence_date,
            KitsaFhirAllergyIntolerance.other_info,
        ).where(
            KitsaFhirAllergyIntolerance.volunteer_id==volunteer_id,
            KitsaFhirAllergyIntolerance.org_id == org_id
        ).order_by(
            desc(KitsaFhirAllergyIntolerance.recorded_date)
        )
    )
    procedures = procedure_result.fetchall()

    return [{
        'clinical_status_coding': item.clinical_status_coding,
        'verification_status_coding': item.verification_status_coding,
        'code_coding': item.code_coding,
        'code_text': item.code_text,
        'patient_reference': item.patient_reference,
        'patient_display': item.patient_display,
        'reaction': item.reaction,
        'source_id': item.source_id,
        'category': item.category,
        'criticality': item.criticality,
        'recorded_date': item.recorded_date.strftime('%Y-%m-%d')
            if isinstance(item.recorded_date, (date, datetime)) else None,
        'onset_date_time': item.onset_date_time.strftime('%Y-%m-%d')
            if isinstance(item.onset_date_time, (date, datetime)) else None,
        'last_occurrence_date': item.last_occurrence_date.strftime('%Y-%m-%d')
            if isinstance(item.last_occurrence_date, (date, datetime)) else None,
        'other_info': item.other_info,
    } for item in procedures]
