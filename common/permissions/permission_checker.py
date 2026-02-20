"""
Permission Checker Service

Core service for checking user permissions across the trial hierarchy.
Implements hierarchical resolution, DENY override, team permissions, and caching.
"""

from typing import Optional, Dict, List, Tuple
from sqlalchemy import select, union_all
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta
import json

from common.sqlalchemy_models.my_trials._main.enum import AccessLevel
from common.sqlalchemy_models.my_trials._main.my_trial_user_access import (
    MyTrialUserTrialAccess,
    MyTrialUserModuleAccess,
    MyTrialUserDeliverableAccess,
    MyTrialUserSectionAccess,
)
from common.sqlalchemy_models.my_trials._main.my_trial_team_access import (
    MyTrialTeam,
    MyTrialTeamMember,
    MyTrialTeamTrialAccess,
    MyTrialTeamModuleAccess,
    MyTrialTeamDeliverableAccess,
    MyTrialTeamSectionAccess,
)
from common.sqlalchemy_models.my_trials._main.my_trials import MyTrial
from common.sqlalchemy_models.users.users import User
from common.cache.redis_session import get_redis_client


class PermissionChecker:
    """
    Checks user permissions with hierarchical resolution and caching
    
    Permission Resolution Rules:
    1. Kitsa admins bypass all checks (automatic ADMIN)
    2. Trial owners (is_owner=True) get automatic ADMIN on entire trial
    3. DENY always wins (overrides any GRANT from user or teams)
    4. Specific permissions override inherited permissions
    5. User gets highest permission from all sources (direct + all teams)
    """
    
    # Cache TTL: 7 days (604800 seconds)
    CACHE_TTL = 604800
    
    def __init__(self, db: AsyncSession, redis=None):
        """
        Initialize permission checker
        
        Args:
            db: AsyncSession for database queries
            redis: Optional Redis client for L2 caching
        """
        self.db = db
        self.redis = redis or get_redis_client()
        # L1 cache: request-scoped (in-memory for current request)
        self._l1_cache: Dict[str, AccessLevel] = {}
    
    async def check_trial_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        required_level: AccessLevel = AccessLevel.VIEW
    ) -> Tuple[bool, AccessLevel]:
        """
        Check if user has required access level to trial
        
        Args:
            user_id: User ID
            org_id: Organization ID
            trial_id: Trial ID
            required_level: Minimum required access level
            
        Returns:
            Tuple of (has_access: bool, actual_level: AccessLevel)
        """
        # Check bypass conditions first
        bypass_level = await self._check_bypass_conditions(user_id, trial_id)
        if bypass_level:
            return (True, bypass_level)
        
        # Check cache
        cache_key = f"perm:trial:{user_id}:{org_id}:{trial_id}"
        cached_level = await self._get_cached_permission(cache_key)
        if cached_level:
            return (cached_level >= required_level, cached_level)
        
        # Fetch and resolve permissions
        actual_level = await self._resolve_trial_permission(user_id, org_id, trial_id)
        
        # Cache the result
        await self._cache_permission(cache_key, actual_level)
        
        return (actual_level >= required_level, actual_level)
    
    async def check_module_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        module_id: int,
        required_level: AccessLevel = AccessLevel.VIEW
    ) -> Tuple[bool, AccessLevel]:
        """
        Check if user has required access level to module
        
        Checks module-level permission, falls back to trial-level if not found
        """
        # Check bypass conditions
        bypass_level = await self._check_bypass_conditions(user_id, trial_id)
        if bypass_level:
            return (True, bypass_level)
        
        # Check cache
        cache_key = f"perm:module:{user_id}:{org_id}:{module_id}"
        cached_level = await self._get_cached_permission(cache_key)
        if cached_level:
            return (cached_level >= required_level, cached_level)
        
        # Resolve: check module-specific then fall back to trial
        actual_level = await self._resolve_module_permission(
            user_id, org_id, trial_id, module_id
        )
        
        await self._cache_permission(cache_key, actual_level)
        return (actual_level >= required_level, actual_level)
    
    async def check_deliverable_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        module_id: int,
        deliverable_id: int,
        required_level: AccessLevel = AccessLevel.VIEW
    ) -> Tuple[bool, AccessLevel]:
        """
        Check if user has required access level to deliverable
        
        Checks deliverable → module → trial (most specific wins)
        """
        bypass_level = await self._check_bypass_conditions(user_id, trial_id)
        if bypass_level:
            return (True, bypass_level)
        
        cache_key = f"perm:deliv:{user_id}:{org_id}:{deliverable_id}"
        cached_level = await self._get_cached_permission(cache_key)
        if cached_level:
            return (cached_level >= required_level, cached_level)
        
        actual_level = await self._resolve_deliverable_permission(
            user_id, org_id, trial_id, module_id, deliverable_id
        )
        
        await self._cache_permission(cache_key, actual_level)
        return (actual_level >= required_level, actual_level)
    
    async def check_section_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        module_id: int,
        deliverable_id: int,
        section_id: int,
        required_level: AccessLevel = AccessLevel.VIEW
    ) -> Tuple[bool, AccessLevel]:
        """
        Check if user has required access level to section
        
        Checks section → deliverable → module → trial (most specific wins)
        """
        bypass_level = await self._check_bypass_conditions(user_id, trial_id)
        if bypass_level:
            return (True, bypass_level)
        
        cache_key = f"perm:section:{user_id}:{org_id}:{section_id}"
        cached_level = await self._get_cached_permission(cache_key)
        if cached_level:
            return (cached_level >= required_level, cached_level)
        
        actual_level = await self._resolve_section_permission(
            user_id, org_id, trial_id, module_id, deliverable_id, section_id
        )
        
        await self._cache_permission(cache_key, actual_level)
        return (actual_level >= required_level, actual_level)
    
    # -------------------------------------------------------------------------
    # Private Methods: Bypass Conditions
    # -------------------------------------------------------------------------
    
    async def _check_bypass_conditions(
        self, user_id: int, trial_id: int
    ) -> Optional[AccessLevel]:
        """
        Check if user should bypass permission checks
        
        Returns ADMIN if:
        - User is Kitsa admin (is_kitsa_admin=True)
        - User is trial owner (is_owner=True in my_trials table)
        
        Returns None if no bypass applies
        """
        # Check if Kitsa admin
        user_result = await self.db.execute(
            select(User.is_kitsa_admin).where(User.id == user_id)
        )
        user = user_result.scalar_one_or_none()
        if user and user:  # is_kitsa_admin is True
            return AccessLevel.ADMIN
        
        # Check if trial owner
        trial_result = await self.db.execute(
            select(MyTrial).where(
                MyTrial.id == trial_id,
                MyTrial.owner_user_id == user_id
            )
        )
        if trial_result.scalar_one_or_none():
            return AccessLevel.ADMIN
        
        return None
    
    # -------------------------------------------------------------------------
    # Private Methods: Permission Resolution
    # -------------------------------------------------------------------------
    
    async def _resolve_trial_permission(
        self, user_id: int, org_id: int, trial_id: int
    ) -> AccessLevel:
        """
        Resolve user's actual permission level for trial
        
        Steps:
        1. Fetch all user direct permissions at trial level
        2. Fetch all team permissions from user's teams
        3. Check for DENY (returns DENY if found)
        4. Return highest permission from all sources
        """
        # Get user's team IDs
        team_ids = await self._get_user_team_ids(user_id, org_id, trial_id)
        
        # Fetch user direct permission
        user_perm_result = await self.db.execute(
            select(MyTrialUserTrialAccess.access_level).where(
                MyTrialUserTrialAccess.trial_id == trial_id,
                MyTrialUserTrialAccess.user_id == user_id,
                MyTrialUserTrialAccess.org_id == org_id,
                MyTrialUserTrialAccess.is_active == True
            )
        )
        user_perm = user_perm_result.scalar_one_or_none()
        
        # Check for user DENY
        if user_perm == 'deny':
            return AccessLevel.DENY
        
        # Fetch team permissions
        team_perms = []
        if team_ids:
            team_perm_result = await self.db.execute(
                select(MyTrialTeamTrialAccess.access_level).where(
                    MyTrialTeamTrialAccess.trial_id == trial_id,
                    MyTrialTeamTrialAccess.team_id.in_(team_ids),
                    MyTrialTeamTrialAccess.is_active == True
                )
            )
            team_perms = [row[0] for row in team_perm_result.fetchall()]
        
        # Check for team DENY
        if 'deny' in team_perms:
            return AccessLevel.DENY
        
        # Get highest permission from all sources
        all_perms = [user_perm] + team_perms if user_perm else team_perms
        all_perms = [p for p in all_perms if p]  # Remove None values
        
        if not all_perms:
            return AccessLevel.NONE
        
        # Convert strings to AccessLevel and return max
        access_levels = [AccessLevel(p) for p in all_perms]
        return max(access_levels)
    
    async def _resolve_module_permission(
        self, user_id: int, org_id: int, trial_id: int, module_id: int
    ) -> AccessLevel:
        """
        Resolve permission for module
        
        Checks module-specific permission first, falls back to trial
        """
        team_ids = await self._get_user_team_ids(user_id, org_id, trial_id)
        
        # Fetch module-level permissions (user + teams)
        user_perm_result = await self.db.execute(
            select(MyTrialUserModuleAccess.access_level).where(
                MyTrialUserModuleAccess.module_id == module_id,
                MyTrialUserModuleAccess.user_id == user_id,
                MyTrialUserModuleAccess.org_id == org_id,
                MyTrialUserModuleAccess.is_active == True
            )
        )
        user_module_perm = user_perm_result.scalar_one_or_none()
        
        if user_module_perm == 'deny':
            return AccessLevel.DENY
        
        team_module_perms = []
        if team_ids:
            team_perm_result = await self.db.execute(
                select(MyTrialTeamModuleAccess.access_level).where(
                    MyTrialTeamModuleAccess.module_id == module_id,
                    MyTrialTeamModuleAccess.team_id.in_(team_ids),
                    MyTrialTeamModuleAccess.is_active == True
                )
            )
            team_module_perms = [row[0] for row in team_perm_result.fetchall()]
        
        if 'deny' in team_module_perms:
            return AccessLevel.DENY
        
        # Get module-level permissions
        module_perms = [user_module_perm] + team_module_perms if user_module_perm else team_module_perms
        module_perms = [p for p in module_perms if p]
        
        if module_perms:
            # Has explicit module permission - return highest
            module_levels = [AccessLevel(p) for p in module_perms]
            return max(module_levels)
        
        # No module permission - inherit from trial
        return await self._resolve_trial_permission(user_id, org_id, trial_id)
    
    async def _resolve_deliverable_permission(
        self, user_id: int, org_id: int, trial_id: int, module_id: int, deliverable_id: int
    ) -> AccessLevel:
        """
        Resolve permission for deliverable
        
        Checks deliverable → module → trial
        """
        team_ids = await self._get_user_team_ids(user_id, org_id, trial_id)
        
        # Fetch deliverable-level permissions
        user_perm_result = await self.db.execute(
            select(MyTrialUserDeliverableAccess.access_level).where(
                MyTrialUserDeliverableAccess.deliverable_id == deliverable_id,
                MyTrialUserDeliverableAccess.user_id == user_id,
                MyTrialUserDeliverableAccess.org_id == org_id,
                MyTrialUserDeliverableAccess.is_active == True
            )
        )
        user_deliv_perm = user_perm_result.scalar_one_or_none()
        
        if user_deliv_perm == 'deny':
            return AccessLevel.DENY
        
        team_deliv_perms = []
        if team_ids:
            team_perm_result = await self.db.execute(
                select(MyTrialTeamDeliverableAccess.access_level).where(
                    MyTrialTeamDeliverableAccess.deliverable_id == deliverable_id,
                    MyTrialTeamDeliverableAccess.team_id.in_(team_ids),
                    MyTrialTeamDeliverableAccess.is_active == True
                )
            )
            team_deliv_perms = [row[0] for row in team_perm_result.fetchall()]
        
        if 'deny' in team_deliv_perms:
            return AccessLevel.DENY
        
        # Check deliverable-level permissions
        deliv_perms = [user_deliv_perm] + team_deliv_perms if user_deliv_perm else team_deliv_perms
        deliv_perms = [p for p in deliv_perms if p]
        
        if deliv_perms:
            deliv_levels = [AccessLevel(p) for p in deliv_perms]
            return max(deliv_levels)
        
        # No deliverable permission - inherit from module
        return await self._resolve_module_permission(user_id, org_id, trial_id, module_id)
    
    async def _resolve_section_permission(
        self, user_id: int, org_id: int, trial_id: int, module_id: int,
        deliverable_id: int, section_id: int
    ) -> AccessLevel:
        """
        Resolve permission for section
        
        Checks section → deliverable → module → trial
        """
        team_ids = await self._get_user_team_ids(user_id, org_id, trial_id)
        
        # Fetch section-level permissions
        user_perm_result = await self.db.execute(
            select(MyTrialUserSectionAccess.access_level).where(
                MyTrialUserSectionAccess.section_id == section_id,
                MyTrialUserSectionAccess.user_id == user_id,
                MyTrialUserSectionAccess.org_id == org_id,
                MyTrialUserSectionAccess.is_active == True
            )
        )
        user_section_perm = user_perm_result.scalar_one_or_none()
        
        if user_section_perm == 'deny':
            return AccessLevel.DENY
        
        team_section_perms = []
        if team_ids:
            team_perm_result = await self.db.execute(
                select(MyTrialTeamSectionAccess.access_level).where(
                    MyTrialTeamSectionAccess.section_id == section_id,
                    MyTrialTeamSectionAccess.team_id.in_(team_ids),
                    MyTrialTeamSectionAccess.is_active == True
                )
            )
            team_section_perms = [row[0] for row in team_perm_result.fetchall()]
        
        if 'deny' in team_section_perms:
            return AccessLevel.DENY
        
        # Check section-level permissions
        section_perms = [user_section_perm] + team_section_perms if user_section_perm else team_section_perms
        section_perms = [p for p in section_perms if p]
        
        if section_perms:
            section_levels = [AccessLevel(p) for p in section_perms]
            return max(section_levels)
        
        # No section permission - inherit from deliverable
        return await self._resolve_deliverable_permission(
            user_id, org_id, trial_id, module_id, deliverable_id
        )
    
    # -------------------------------------------------------------------------
    # Private Methods: Helper Functions
    # -------------------------------------------------------------------------
    
    async def _get_user_team_ids(
        self, user_id: int, org_id: int, trial_id: int
    ) -> List[int]:
        """Get list of team IDs user belongs to in this trial"""
        result = await self.db.execute(
            select(MyTrialTeamMember.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamMember.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.trial_id == trial_id,
                MyTrialTeam.is_active == True
            )
        )
        return [row[0] for row in result.fetchall()]
    
    # -------------------------------------------------------------------------
    # Private Methods: Caching
    # -------------------------------------------------------------------------
    
    async def _get_cached_permission(self, cache_key: str) -> Optional[AccessLevel]:
        """
        Get permission from cache (L1 then L2)
        
        Returns None if not cached
        """
        # Check L1 cache (request-scoped)
        if cache_key in self._l1_cache:
            return self._l1_cache[cache_key]
        
        # Check L2 cache (Redis)
        if self.redis:
            try:
                cached_value = await self.redis.get(cache_key)
                if cached_value:
                    level = AccessLevel(cached_value.decode())
                    # Populate L1 cache
                    self._l1_cache[cache_key] = level
                    return level
            except Exception:
                # Redis failure - continue without cache
                pass
        
        return None
    
    async def _cache_permission(self, cache_key: str, level: AccessLevel):
        """Cache permission in L1 and L2"""
        # Store in L1 cache
        self._l1_cache[cache_key] = level
        
        # Store in L2 cache (Redis)
        if self.redis:
            try:
                await self.redis.setex(
                    cache_key,
                    self.CACHE_TTL,
                    level.value
                )
            except Exception:
                # Redis failure - continue without cache
                pass
    
    # -------------------------------------------------------------------------
    # Public Methods: Cache Invalidation
    # -------------------------------------------------------------------------
    
    async def invalidate_user_cache(self, user_id: int, org_id: int, trial_id: int):
        """
        Invalidate all cached permissions for a user in a trial
        
        Call this when:
        - User permissions are granted/revoked
        - User joins/leaves a team
        - Team permissions change
        """
        if not self.redis:
            return
        
        try:
            # Delete all permission cache keys for this user/trial
            patterns = [
                f"perm:trial:{user_id}:{org_id}:{trial_id}",
                f"perm:module:{user_id}:{org_id}:*",
                f"perm:deliv:{user_id}:{org_id}:*",
                f"perm:section:{user_id}:{org_id}:*",
            ]
            
            for pattern in patterns:
                keys = await self.redis.keys(pattern)
                if keys:
                    await self.redis.delete(*keys)
        except Exception:
            # Redis failure - cache will expire naturally
            pass
    
    async def invalidate_team_cache(self, team_id: int, trial_id: int):
        """
        Invalidate cache for all users in a team
        
        Call this when:
        - Team permissions are granted/revoked
        - Team is deleted
        """
        if not self.redis:
            return
        
        try:
            # Get all users in team
            result = await self.db.execute(
                select(MyTrialTeamMember.user_id, MyTrialTeamMember.org_id).where(
                    MyTrialTeamMember.team_id == team_id,
                    MyTrialTeamMember.is_active == True
                )
            )
            
            for user_id, org_id in result.fetchall():
                await self.invalidate_user_cache(user_id, org_id, trial_id)
        except Exception:
            pass
