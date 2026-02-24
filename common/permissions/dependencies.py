"""
FastAPI Dependencies for Permission Checking

Provides easy-to-use dependencies for route protection:
- require_trial_access()
- require_module_access()
- require_deliverable_access()
- require_section_access()

Usage in routes:
    @router.get("/trials/{trial_id}")
    async def get_trial(
        trial_id: int,
        user = Depends(require_trial_access(AccessLevel.VIEW))
    ):
        # User guaranteed to have VIEW access
        ...
"""

from typing import Callable
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from common.db.session import get_async_db
from common.auth.dependencies import get_current_user_context
from common.sqlalchemy_models.my_trials._main.enum import AccessLevel
from .permission_checker import PermissionChecker


async def get_permission_checker(
    db: AsyncSession = Depends(get_async_db)
) -> PermissionChecker:
    """Get PermissionChecker instance"""
    return PermissionChecker(db)


def require_trial_access(required_level: AccessLevel = AccessLevel.VIEW):
    """
    Dependency factory for trial-level access control
    
    Usage:
        @router.get("/trials/{trial_id}")
        async def get_trial(
            trial_id: int,
            user = Depends(require_trial_access(AccessLevel.VIEW))
        ):
            ...
    
    Args:
        required_level: Minimum required access level
        
    Returns:
        FastAPI dependency that checks access and returns user
        
    Raises:
        HTTPException 403 if access denied
    """
    async def check_access(
        trial_id: int,
        user_context: dict = Depends(get_current_user_context),
        checker: PermissionChecker = Depends(get_permission_checker)
    ) -> dict:
        has_access, actual_level = await checker.check_trial_access(
            user_id=user_context["user_id"],
            org_id=user_context["active_org_id"],
            trial_id=trial_id,
            required_level=required_level
        )
        
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {required_level.value}, Actual: {actual_level.value}"
            )
        
        user_context["trial_access_level"] = actual_level
        return user_context
    
    return check_access


def require_module_access(required_level: AccessLevel = AccessLevel.VIEW):
    """
    Dependency factory for module-level access control
    
    Usage:
        @router.get("/modules/{module_id}")
        async def get_module(
            trial_id: int,
            module_id: int,
            user = Depends(require_module_access(AccessLevel.VIEW))
        ):
            ...
    """
    async def check_access(
        trial_id: int,
        module_id: int,
        user_context: dict = Depends(get_current_user_context),
        checker: PermissionChecker = Depends(get_permission_checker)
    ) -> dict:
        has_access, actual_level = await checker.check_module_access(
            user_id=user_context["user_id"],
            org_id=user_context["active_org_id"],
            trial_id=trial_id,
            module_id=module_id,
            required_level=required_level
        )
        
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {required_level.value}, Actual: {actual_level.value}"
            )
        
        user_context["module_access_level"] = actual_level
        return user_context
    
    return check_access


def require_deliverable_access(required_level: AccessLevel = AccessLevel.VIEW):
    """
    Dependency factory for deliverable-level access control
    
    Usage:
        @router.get("/deliverables/{deliverable_id}")
        async def get_deliverable(
            trial_id: int,
            module_id: int,
            deliverable_id: int,
            user = Depends(require_deliverable_access(AccessLevel.VIEW))
        ):
            ...
    """
    async def check_access(
        trial_id: int,
        module_id: int,
        deliverable_id: int,
        user_context: dict = Depends(get_current_user_context),
        checker: PermissionChecker = Depends(get_permission_checker)
    ) -> dict:
        has_access, actual_level = await checker.check_deliverable_access(
            user_id=user_context["user_id"],
            org_id=user_context["active_org_id"],
            trial_id=trial_id,
            module_id=module_id,
            deliverable_id=deliverable_id,
            required_level=required_level
        )
        
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {required_level.value}, Actual: {actual_level.value}"
            )
        
        user_context["deliverable_access_level"] = actual_level
        return user_context
    
    return check_access


def require_section_access(required_level: AccessLevel = AccessLevel.VIEW):
    """
    Dependency factory for section-level access control
    
    Usage:
        @router.get("/sections/{section_id}")
        async def get_section(
            trial_id: int,
            module_id: int,
            deliverable_id: int,
            section_id: int,
            user = Depends(require_section_access(AccessLevel.VIEW))
        ):
            ...
    """
    async def check_access(
        trial_id: int,
        module_id: int,
        deliverable_id: int,
        section_id: int,
        user_context: dict = Depends(get_current_user_context),
        checker: PermissionChecker = Depends(get_permission_checker)
    ) -> dict:
        has_access, actual_level = await checker.check_section_access(
            user_id=user_context["user_id"],
            org_id=user_context["active_org_id"],
            trial_id=trial_id,
            module_id=module_id,
            deliverable_id=deliverable_id,
            section_id=section_id,
            required_level=required_level
        )
        
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {required_level.value}, Actual: {actual_level.value}"
            )
        
        user_context["section_access_level"] = actual_level
        return user_context
    
    return check_access


async def get_current_user_permissions(
    trial_id: int,
    user_context: dict = Depends(get_current_user_context),
    checker: PermissionChecker = Depends(get_permission_checker)
) -> dict:
    """
    Get current user's permission summary for a trial
    
    Useful for frontend to show what user can access
    
    Returns:
        Dict with permission levels at all hierarchy levels
    """
    user_id = user_context["user_id"]
    org_id = user_context["active_org_id"]
    has_trial, trial_level = await checker.check_trial_access(
        user_id, org_id, trial_id, AccessLevel.VIEW
    )
    
    return {
        "user_id": user_id,
        "org_id": org_id,
        "trial_id": trial_id,
        "trial_access_level": trial_level.value if has_trial else "none",
        "can_view_trial": trial_level >= AccessLevel.VIEW,
        "can_edit_trial": trial_level >= AccessLevel.MEMBER,
        "can_manage_permissions": trial_level >= AccessLevel.ADMIN,
    }
