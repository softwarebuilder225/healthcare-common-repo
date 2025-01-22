from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from sqlalchemy_models.smart_match import SmartMatchJobs


async def upsert_smart_match_job(
    session: AsyncSession,
    org_id: str,
    nct_id: str,
    eligibility_version_id: int,
    job_id: int,
    status_column: str,
    status_value: Dict[str, Any],
    user_id: str,
    additional_values: Optional[Dict[str, Any]] = None,
    auto_commit: bool = False,
):
    """
    Upsert a SmartMatchJobs record with status updates.

    Args:
        session: AsyncSession instance
        org_id: Organization ID
        nct_id: NCT ID
        eligibility_version_id: Eligibility version ID
        job_id: Job ID
        status_column: Name of the status column to update (e.g., 'status_ehr_embed')
        status_value: Dictionary containing the status update
        user_id: User ID performing the operation
        additional_values: Optional dictionary of additional columns to update

    Returns:
        Updated SmartMatchJobs instance
    """
    now = datetime.utcnow()

    # Prepare base values for insert/update
    base_values = {
        'org_id': org_id,
        'nct_id': nct_id,
        'eligibility_version_id': eligibility_version_id,
        'job_id': job_id,
        status_column: status_value,
        'last_updated_user_id': user_id,
        'last_updated_timestamp': now
    }

    # Add additional values if provided
    if additional_values:
        base_values.update(additional_values)

    # Prepare insert statement with on_conflict_do_update
    insert_stmt = insert(SmartMatchJobs).values(
        **base_values,
        created_user_id=user_id,
        created_timestamp=now
    )

    # Define the update values (exclude created_* fields from updates)
    update_values = base_values.copy()
    
    # Execute upsert
    stmt = insert_stmt.on_conflict_do_update(
        constraint='uq_kitsa_smart_match_jobs',
        set_=update_values
    )

    await session.execute(stmt)

    if auto_commit:
        await session.commit()


if __name__ == "__main__":
    # Test the function
    input_dict = {'org_id': 'ihm', 'volunteer_id': '06216117a5624fede4fbe8ae3c3537fca11acda785ef343d5efc5eb00232fabb', 'nct_id': 'NCT05966480', 'eligibility_version_id': 1, 'job_id': 1, 'exclusion': [{'criteria_id': 44, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 45, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 46, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 47, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 48, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 49, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 50, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 51, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 52, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 53, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 54, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 55, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}, {'criteria_id': 56, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'undetermined'}], 'gender': {'criteria_id': 1, 'criteria_weight': None, 'match': 'met', 'verified': 'met'}, 'inclusion': [{'criteria_id': 42, 'criteria_weight': None, 'match': 'undetermined', 'verified': 'met'}, {'criteria_id': 43, 'criteria_weight': None, 'match': 'met', 'verified': 'met'}], 'maximum_age': {'criteria_id': 3, 'criteria_weight': None, 'match': 'met', 'verified': 'met'}, 'minimum_age': {'criteria_id': 2, 'criteria_weight': None, 'match': 'met', 'verified': 'met'}}
