"""
Permission-related utility helpers shared across module dashboards.
"""

from typing import Dict, Any, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from common.sqlalchemy_models.my_trials._main.my_trial import MyTrialModule
from common.sqlalchemy_models.my_trials._main.enum import ModuleType


async def fetch_trial_module_map(
    db: AsyncSession,
    trial_ids: List[int],
    module_uq_id: ModuleType,
) -> Dict[int, Dict[str, Any]]:
    """
    Batch-fetch module metadata for a list of trial IDs, scoped to one module type.

    Returns a dict mapping trial_id → {module_id, status}.
    Single query – avoids N+1 per trial. Safe to call with an empty list.

    Usage:
        from common.permissions.utils_permissions import fetch_trial_module_map
        from common.sqlalchemy_models.my_trials._main.enum import ModuleType

        module_map = await fetch_trial_module_map(db, trial_ids, ModuleType.KSCRIBE)
    """
    if not trial_ids:
        return {}

    result = await db.execute(
        select(
            MyTrialModule.trial_id.label("trial_id"),
            MyTrialModule.id.label("module_id"),
            MyTrialModule.status.label("module_status"),
        ).where(
            MyTrialModule.trial_id.in_(trial_ids),
            MyTrialModule.module_uq_id == module_uq_id,
            MyTrialModule.is_active == True,
        )
    )
    return {
        row.trial_id: {
            "module_id": row.module_id,
            "status": row.module_status.value if row.module_status else None,
        }
        for row in result.fetchall()
    }
