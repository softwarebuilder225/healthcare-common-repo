from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from sqlalchemy_models.smart_match import SmartMatchJobs


async def smart_match_job_status(
    session: AsyncSession,
    org_id: str,
    nct_id: str,
    version_id: int,
    job_id: int,
    user_id: str                                = None,
    status_column: str                          = '',
    status_value                                = None,
    additional_values: Optional[Dict[str, Any]] = None,
    auto_commit: bool                           = True,
):

    now = datetime.now(tz=None)

    if status_value.get('status') not in ['IN PROGRESS', 'SUCCESS', 'ERROR', 'PARTIAL SUCCESS']:
        raise ValueError(f"Invalid status: {status_value.get('status')}")
    
    if status_value.get('status') in ['SUCCESS', 'ERROR', 'PARTIAL SUCCESS'] and 'completed_at' not in status_value:
        status_value['completed_at'] = str(now)


    # Prepare base values for insert/update
    base_values = {
        'org_id'                    : org_id,
        'nct_id'                    : nct_id,
        'version_id'                : version_id,
        'job_id'                    : job_id,
        status_column               : status_value,
        'last_updated_user_id'      : user_id,
        'last_updated_timestamp'    : now
    }

    # Add additional values if provided
    if additional_values:
        base_values.update(additional_values)

    # Prepare insert statement with on_conflict_do_update
    insert_stmt = insert(SmartMatchJobs).values(
        **base_values,
        created_user_id     = user_id,
        created_timestamp   = now
    )

    # Define the update values (exclude created_* fields from updates)
    update_values = base_values.copy()
    
    # Execute upsert
    stmt = insert_stmt.on_conflict_do_update( constraint='uq_kitsa_smart_match_jobs', set_=update_values)

    await session.execute(stmt)

    if auto_commit:
        await session.commit()