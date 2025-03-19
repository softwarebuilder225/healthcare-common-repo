import os
import re
import glob
import base64
import logging
from typing import Dict, List, Set, Union
from datetime import datetime, date, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy_models.fhir import (
    KitsaFhirPatient, KitsaFhirPatientAddress, KitsaFhirCarePlan, KitsaFhirMedication, KitsaFhirMedicationRequest,
    KitsaFhirDiagnosticReport, KitsaFhirCondition, KitsaFhirObservationVitalSign, KitsaFhirObservationLabResult, KitsaFhirDocumentReference
)


logger = logging.getLogger(__name__)


def str_to_date(date_str: str) -> date:
    if not date_str:
        return None

    if re.search(r'^(\d{4}\-\d{2}\-\d{2})', date_str):
        return datetime.strptime(date_str[:10], '%Y-%m-%d')
    else:
        logger.warning(f'Unsupported format found: {date_str}')
        return None


def str_to_datetime(date_str: str) -> datetime:
    """Parse datetime string and return UTC datetime with timezone info."""
    if not date_str:
        return None
    try:
        # Parse the datetime string and convert to UTC
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        if dt.tzinfo:
            dt = dt.astimezone(timezone.utc)
        return dt  # Keep timezone info for the new model
    except Exception as e:
        logger.error(f"Error parsing datetime {date_str}: {str(e)}")
        return None


def flatten_json(json_obj: dict) -> dict:
    """
    Flatten a nested JSON object with the following rules:
    - Convert CamelCase keys to snake_case
    - Keep list values as they are
    - Flatten nested dictionaries by joining parent and child keys with underscore

    Args:
        json_obj (dict): The JSON object to flatten

    Returns:
        dict: Flattened JSON object
    """
    result = {}
    
    def camel_to_snake(s):
        """Convert CamelCase to snake_case"""
        import re
        s = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', s)
        return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s).lower()
    
    def process_item(obj, parent_key=None):
        """Process each item in the JSON object recursively"""
        if isinstance(obj, dict):
            for key, value in obj.items():
                snake_key = camel_to_snake(key)
                new_key = f"{parent_key}_{snake_key}" if parent_key else snake_key
                
                if isinstance(value, list):
                    result[new_key] = value
                elif isinstance(value, dict):
                    process_item(value, new_key)
                else:
                    result[new_key] = value
        elif isinstance(obj, list):
            result[parent_key] = obj
    
    process_item(json_obj)
    return result


def convert_to_match_model(
    json_obj: dict, ModelClass,
    rename_keys: Dict[str, str] = {
        'id': 'source_id'
    },
    ignore_keys: List[str] = ['meta_version_id', 'resource_type'],
    other_info_col_name: str = 'other_info'
) -> dict:
    result = {}
    result[other_info_col_name] = {}

    for key, value in json_obj.items():
        if key in ignore_keys:
            continue

        if key in rename_keys:
            result[rename_keys[key]] = value
        elif key in ModelClass.__table__.columns:
            result[key] = value
        else:
            result[other_info_col_name][key] = value

    for col in ModelClass.__table__.columns:
        if col.name in ['id', 'last_updated_timestamp']:
            continue

        if col.name not in result:
            result[col.name] = None

    return result


async def get_valid_volunteer_ids(session: AsyncSession, org_id: str, ehr: str) -> Set[str]:
    """Fetch all valid volunteer IDs from KitsaFhirPatient table."""
    result = await session.execute(
        select(KitsaFhirPatient.volunteer_id)
        .where(
            KitsaFhirPatient.org_id==org_id,
            KitsaFhirPatient.ehr==ehr
        )
    )
    return {row[0] for row in result.fetchall()}


def decode_base64_content(encoded_data: str) -> str:
    """Decode base64 encoded content and handle multiple encodings."""
    try:
        # Some content might be encoded multiple times
        decoded = encoded_data
        while True:
            try:
                decoded_bytes = base64.b64decode(decoded)
                decoded = decoded_bytes.decode('utf-8')
            except:
                break
        return decoded
    except Exception as e:
        logger.error(f"Error decoding base64 content: {str(e)}")
        return ""


def get_file_paths(folder_path: str, patterns: Union[str, List[str]]):
    # Use glob to get all file paths matching the pattern in the folder
    if isinstance(patterns, str):
        patterns = [patterns]

    files = []
    for pattern in patterns:
        files += glob.glob(os.path.join(folder_path, "**", pattern))

    return files


async def delete_model_by_volunteer_ids(session: AsyncSession, ModelClass, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    logger.debug(f'Deleting {ModelClass.__name__} by Volunteer IDs.')
    result = await session.execute(
        ModelClass.__table__.delete().where(
            ModelClass.org_id==org_id,
            ModelClass.ehr==ehr,
            ModelClass.volunteer_id.in_(volunteer_ids),
        )
    )
    if result.rowcount > 0:
        logger.info(f'Deleted {result.rowcount} {ModelClass.__name__} by Volunteer IDs.')

    return result.rowcount


async def delete_address_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirPatientAddress, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_care_plan_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirCarePlan, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_document_reference_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirDocumentReference, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_medication_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirMedication, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_medication_request_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirMedicationRequest, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_diagnostic_report_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirDiagnosticReport, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_condition_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirCondition, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_observation_vs_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirObservationVitalSign, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_observation_lb_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]) -> int:
    return await delete_model_by_volunteer_ids(session, KitsaFhirObservationLabResult, org_id=org_id, ehr=ehr, volunteer_ids=volunteer_ids)


async def delete_by_volunteer_ids(session: AsyncSession, org_id: str, ehr: str, volunteer_ids: Set[str]):
    if not volunteer_ids:
        return

    await delete_care_plan_by_volunteer_ids(session, org_id, ehr, volunteer_ids)
    await delete_document_reference_by_volunteer_ids(session, org_id, ehr, volunteer_ids)
    await delete_address_by_volunteer_ids(session, org_id, ehr, volunteer_ids)
    await delete_medication_by_volunteer_ids(session, org_id, ehr, volunteer_ids)
    await delete_diagnostic_report_by_volunteer_ids(session, org_id, ehr, volunteer_ids)
    await delete_condition_by_volunteer_ids(session, org_id, ehr, volunteer_ids)
    await delete_observation_vs_by_volunteer_ids(session, org_id, ehr, volunteer_ids)
    await delete_observation_lb_by_volunteer_ids(session, org_id, ehr, volunteer_ids)


async def delete_model_by_org_id(session: AsyncSession, ModelClass, org_id: str, ehr: str) -> int:
    logger.debug(f'Deleting all {ehr} {ModelClass.__name__} for {org_id}.')
    result = await session.execute(
        ModelClass.__table__.delete().where(
            ModelClass.org_id == org_id,
            ModelClass.ehr == ehr
        )
    )
    if result.rowcount > 0:
        logger.info(f'Deleted {result.rowcount} {ModelClass.__name__} for organization {org_id}.')

    return result.rowcount


async def delete_patient_by_org_id(session: AsyncSession, org_id: str, ehr: str):
    await delete_model_by_org_id(session, KitsaFhirPatient, org_id=org_id, ehr=ehr)
    await delete_model_by_org_id(session, KitsaFhirPatientAddress, org_id=org_id, ehr=ehr)


async def delete_care_plan_by_org_id(session: AsyncSession, org_id: str, ehr: str):
    return await delete_model_by_org_id(session, KitsaFhirCarePlan, org_id=org_id, ehr=ehr)


async def delete_medication_by_org_id(session: AsyncSession, org_id: str, ehr: str) -> int:
    return await delete_model_by_org_id(session, KitsaFhirMedication, org_id=org_id, ehr=ehr)


async def delete_diagnostic_report_by_org_id(session: AsyncSession, org_id: str, ehr: str) -> int:
    return await delete_model_by_org_id(session, KitsaFhirDiagnosticReport, org_id=org_id, ehr=ehr)


async def delete_conditions_by_org_id(session: AsyncSession, org_id: str, ehr: str) -> int:
    return await delete_model_by_org_id(session, KitsaFhirCondition, org_id=org_id, ehr=ehr)


async def delete_observation_by_org_id(session: AsyncSession, org_id: str, ehr: str) -> int:
    return await delete_model_by_org_id(session, KitsaFhirObservationVitalSign, org_id=org_id, ehr=ehr)


async def clean_by_org_id(session: AsyncSession, org_id: str, ehr: str, force_clean: bool = False):
    STAGE = os.getenv('STAGE')
    if STAGE == 'prd':
        if not force_clean:
            raise Exception(f'You can not clean {STAGE} {ehr} data for {org_id} without `force_clean=True`')

    logger.warning(f'Cleaning {ehr} Data for {org_id} in {STAGE}')

    await delete_patient_by_org_id(session, org_id, ehr)
    await delete_care_plan_by_org_id(session, org_id, ehr)
    await delete_medication_by_org_id(session, org_id, ehr)
    await delete_diagnostic_report_by_org_id(session, org_id, ehr)
    await delete_conditions_by_org_id(session, org_id, ehr)
    await delete_observation_by_org_id(session, org_id, ehr)
