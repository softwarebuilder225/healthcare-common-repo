"""
Conversation Access Helpers

Reusable functions for verifying a user's right to access a conversation and its
section hierarchy.  These are pulled out of the chat handler so any handler that
deals with conversation-scoped data (KB results, websocket, etc.) can use the
same logic without importing from application code.

Functions
---------
get_conversation_section_info
    Returns (user_id, section_id, trial_id, module_id, deliverable_id) for a
    conversation, using a 3-day Redis cache to avoid repeated DB queries on the
    hot message-send path.

check_section_access
    Verifies the caller has the required AccessLevel on a section and returns
    the MyTrialSection row.

check_conversation_access
    Combines get_conversation_section_info + ownership check + check_section_access
    into one call.  This is the function most handlers should use.
"""

import json
import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from common.permissions.permission_checker import PermissionChecker
from common.sqlalchemy_models.my_trials._main.enum import AccessLevel
from common.sqlalchemy_models.my_trials._main.my_trial import MyTrialSection
from common.sqlalchemy_models.my_trials._agent.chat import Conversation

logger = logging.getLogger(__name__)


async def get_conversation_section_info(
    db: AsyncSession,
    conversation_id: int,
) -> tuple[int, int, int, int, int]:
    """
    Return (user_id, section_id, trial_id, module_id, deliverable_id) for a
    conversation, caching the result in Redis for 3 days.

    Cache hit  : ~1 ms
    Cache miss : ~10–50 ms (DB query), then cached

    Raises
    ------
    HTTPException 404  – conversation not found
    HTTPException 400  – conversation has no section
    HTTPException 404  – section not found
    """
    from common.cache.redis_config import get_redis_client

    cache_key = f"access:conversation:{conversation_id}"
    redis = await get_redis_client()

    if redis:
        try:
            cached = await redis.get(cache_key)
            if cached:
                data = json.loads(cached.decode())
                return (
                    data["user_id"],
                    data["section_id"],
                    data["trial_id"],
                    data["module_id"],
                    data["deliverable_id"],
                )
        except Exception:
            pass  # Cache miss — fall through to DB

    conversation = (await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )).scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if not conversation.section_id:
        raise HTTPException(status_code=400, detail="Conversation has no section")

    section = (await db.execute(
        select(MyTrialSection).where(MyTrialSection.id == conversation.section_id)
    )).scalar_one_or_none()

    if not section:
        raise HTTPException(status_code=404, detail="Section not found")

    hierarchy_data = {
        "user_id":        conversation.user_id,
        "section_id":     section.id,
        "trial_id":       section.trial_id,
        "module_id":      section.module_id,
        "deliverable_id": section.deliverable_id,
    }

    if redis:
        try:
            await redis.setex(cache_key, 259200, json.dumps(hierarchy_data))  # 3 days
        except Exception:
            pass  # Cache write failure is non-fatal

    return (
        conversation.user_id,
        section.id,
        section.trial_id,
        section.module_id,
        section.deliverable_id,
    )


async def check_section_access(
    db: AsyncSession,
    user_id: int,
    org_id: int,
    section_id: int,
    required_level: AccessLevel,
) -> MyTrialSection:
    """
    Verify the caller has *required_level* access to *section_id*.

    Returns
    -------
    MyTrialSection  – if access is granted

    Raises
    ------
    HTTPException 404  – section not found
    HTTPException 403  – access denied
    """
    section = (await db.execute(
        select(MyTrialSection).where(MyTrialSection.id == section_id)
    )).scalar_one_or_none()

    if not section:
        raise HTTPException(status_code=404, detail="Section not found")

    checker = PermissionChecker(db)
    has_access, actual_level = await checker.check_section_access(
        user_id=user_id,
        org_id=org_id,
        trial_id=section.trial_id,
        module_id=section.module_id,
        deliverable_id=section.deliverable_id,
        section_id=section_id,
        required_level=required_level,
    )

    if not has_access:
        raise HTTPException(
            status_code=403,
            detail=f"Access denied. Required: {required_level.value}, actual: {actual_level.value}",
        )

    return section


async def check_conversation_access(
    db: AsyncSession,
    user_id: int,
    org_id: int,
    conversation_id: int,
    required_level: AccessLevel,
) -> None:
    """
    Verify the caller owns *conversation_id* and has *required_level* access to
    its section.

    Performance
    -----------
    - Cache hit  : ~2 ms (Redis conversation lookup + Redis permission check)
    - Cache miss : ~10–50 ms (DB query + Redis permission check)
    - Non-owners are rejected immediately without a section permission query.

    Raises
    ------
    HTTPException 404  – conversation not found
    HTTPException 403  – caller does not own the conversation, or access denied
    """
    owner_id, section_id, trial_id, module_id, deliverable_id = (
        await get_conversation_section_info(db=db, conversation_id=conversation_id)
    )

    # Conversations are private to their owner
    if owner_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You do not own this conversation.",
        )

    checker = PermissionChecker(db)
    has_access, actual_level = await checker.check_section_access(
        user_id=user_id,
        org_id=org_id,
        trial_id=trial_id,
        module_id=module_id,
        deliverable_id=deliverable_id,
        section_id=section_id,
        required_level=required_level,
    )

    if not has_access:
        raise HTTPException(
            status_code=403,
            detail=f"Access denied. Required: {required_level.value}, actual: {actual_level.value}",
        )
