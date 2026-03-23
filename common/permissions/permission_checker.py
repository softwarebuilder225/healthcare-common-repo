"""
Permission Checker Service

Consistent user-first caching design:
  • Hierarchical permissions: access:user:{user_id}:{org_id}:trial:{trial_id}
  • Stage permissions: access:user:{user_id}:{org_id}:trial:{trial_id}:stages:{section_id}
  • User trial list (per module): access:user:{user_id}:{org_id}:trials:{module_uq_id}
  • Granular invalidation at any level
  • 5 queries per trial on cold load, 0 on cache hit

Resolution rules:
  • DENY cascades: a DENY at any level wins over every grant at every child level
  • DENY wins even over trial owners — no principal is exempt
  • Stages → explicit assignment required (even for owners/admins)
  • Most specific non-DENY grant wins (section > deliverable > module > trial)
  • No explicit grant → NONE
"""

import json
from dataclasses import dataclass, asdict
from typing import Optional, Dict, List, Tuple, Set

from sqlalchemy import select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from common.sqlalchemy_models.my_trials._main.enum import AccessLevel, ModuleType
from common.sqlalchemy_models.my_trials._main.my_trial_user_access import (
    MyTrialUser,
    MyTrialUserTrialAccess,
    MyTrialUserModuleAccess,
    MyTrialUserDeliverableAccess,
    MyTrialUserSectionAccess,
    MyTrialUserStageAccess,
)
from common.sqlalchemy_models.my_trials._main.my_trial_team_access import (
    MyTrialTeam,
    MyTrialTeamMember,
    MyTrialTeamTrialAccess,
    MyTrialTeamModuleAccess,
    MyTrialTeamDeliverableAccess,
    MyTrialTeamSectionAccess,
)
from common.sqlalchemy_models.my_trials._main.my_trial import (
    MyTrial,
    MyTrialModule,
    MyTrialDeliverable,
    MyTrialSection,
    MyTrialStage,
)
from common.cache.redis_session import get_redis_client


@dataclass
class TrialPermissions:
    """Permissions data for a single trial"""
    is_owner: bool
    explicit: Dict[str, int]  # key → AccessLevel.value (JSON-serializable)
    module_meta: Dict[int, Dict]
    deliv_meta: Dict[int, Dict]
    section_meta: Dict[int, Dict]


class PermissionChecker:
    """
    Per-request permission checker with hybrid per-trial caching.
    
    Each trial loaded on-demand. Results cached in Redis per trial.
    Redis ensures consistency across multiple containers.
    """

    CACHE_TTL = 604800  # 7 days

    def __init__(self, db: AsyncSession, redis=None):
        self.db = db
        self.redis = redis
        self._redis_initialized = redis is not None

    # ──────────────────────────────────────────────────────────────────────────
    # Public: Access checks
    # ──────────────────────────────────────────────────────────────────────────

    async def check_trial_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        required_level: AccessLevel = AccessLevel.VIEW,
    ) -> Tuple[bool, AccessLevel]:
        """Check if user has required access level to trial."""
        perms = await self._load_trial(user_id, org_id, trial_id)
        level = self._resolve_effective(perms, trial_id)
        if level == AccessLevel.DENY:
            return (False, AccessLevel.DENY)
        if perms.is_owner:
            return (True, AccessLevel.ADMIN)
        return (level >= required_level, level)

    async def check_module_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        module_id: int,
        required_level: AccessLevel = AccessLevel.VIEW,
    ) -> Tuple[bool, AccessLevel]:
        """Check if user has required access level to module."""
        perms = await self._load_trial(user_id, org_id, trial_id)
        level = self._resolve_effective(perms, trial_id, module_id=module_id)
        if level == AccessLevel.DENY:
            return (False, AccessLevel.DENY)
        if perms.is_owner:
            return (True, AccessLevel.ADMIN)
        return (level >= required_level, level)

    async def check_deliverable_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        module_id: int,
        deliverable_id: int,
        required_level: AccessLevel = AccessLevel.VIEW,
    ) -> Tuple[bool, AccessLevel]:
        """Check if user has required access level to deliverable."""
        perms = await self._load_trial(user_id, org_id, trial_id)
        level = self._resolve_effective(perms, trial_id, module_id, deliverable_id)
        if level == AccessLevel.DENY:
            return (False, AccessLevel.DENY)
        if perms.is_owner:
            return (True, AccessLevel.ADMIN)
        return (level >= required_level, level)

    async def check_section_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        module_id: int,
        deliverable_id: int,
        section_id: int,
        required_level: AccessLevel = AccessLevel.VIEW,
    ) -> Tuple[bool, AccessLevel]:
        """Check if user has required access level to section."""
        perms = await self._load_trial(user_id, org_id, trial_id)
        level = self._resolve_effective(perms, trial_id, module_id, deliverable_id, section_id)
        if level == AccessLevel.DENY:
            return (False, AccessLevel.DENY)
        if perms.is_owner:
            return (True, AccessLevel.ADMIN)
        return (level >= required_level, level)

    async def check_stage_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        section_id: int,
        stage_id: int,
        required_level: AccessLevel = AccessLevel.MEMBER,
    ) -> Tuple[bool, AccessLevel]:
        """
        Check if user has access to a workflow stage.
        
        Stages are managed through the workflow system (MyTrialUserStageAccess),
        NOT through hierarchical permissions. Stage access must be explicitly granted.
        
        IMPORTANT: Even trial owners and Kitsa admins must be explicitly assigned
        to a stage to have access. This ensures workflow integrity.
        
        VIEW rule: Any user assigned to at least one stage in a section can VIEW
        all stages in that section. This lets authors see reviewer/approver stages
        and vice versa after content is forwarded. MEMBER+ still requires an
        explicit assignment on the specific stage (for edit/advance/retreat operations).
        """
        # Get cached stage permissions for this section
        stage_perms = await self.get_section_stage_permissions(user_id, org_id, trial_id, section_id)
        
        if stage_id in stage_perms:
            level = stage_perms[stage_id]
            return (level >= required_level, level)
        
        # If VIEW access is requested and the user participates in any stage of this
        # section, grant VIEW so all workflow participants can see all stages.
        if required_level <= AccessLevel.VIEW and stage_perms:
            return (True, AccessLevel.VIEW)
        
        return (False, AccessLevel.NONE)

    async def get_section_stage_permissions(
        self, user_id: int, org_id: int, trial_id: int, section_id: int
    ) -> Dict[int, AccessLevel]:
        """
        Get all stage permissions for a section (cached).
        
        Returns: Dict mapping stage_id → AccessLevel
        Cache key: access:user:{user_id}:{org_id}:trial:{trial_id}:stages:{section_id}
        """
        cache_key = f"access:user:{user_id}:{org_id}:trial:{trial_id}:stages:{section_id}"
        await self._ensure_redis()
        
        # Check cache
        if self.redis:
            try:
                cached = await self.redis.get(cache_key)
                if cached:
                    data = json.loads(cached.decode())
                    return {int(k): AccessLevel(v) for k, v in data.items()}
            except Exception:
                pass
        
        # Load from DB
        result = await self.db.execute(
            select(
                MyTrialUserStageAccess.stage_id,
                MyTrialUserStageAccess.access_level,
            ).where(
                MyTrialUserStageAccess.section_id == section_id,
                MyTrialUserStageAccess.user_id == user_id,
                MyTrialUserStageAccess.org_id == org_id,
                MyTrialUserStageAccess.is_active == True,
            )
        )
        
        stage_perms = {row[0]: AccessLevel(row[1]) for row in result.all()}
        
        # Cache result
        if self.redis:
            try:
                cache_data = {str(k): v.value for k, v in stage_perms.items()}
                await self.redis.setex(cache_key, self.CACHE_TTL, json.dumps(cache_data))
            except Exception:
                pass
        
        return stage_perms

    # ──────────────────────────────────────────────────────────────────────────
    # Public: Trial access summary (for handlers)
    # ──────────────────────────────────────────────────────────────────────────

    async def get_trial_access_summary(
        self, user_id: int, org_id: int, trial_id: int
    ) -> Dict:
        """
        Get permission summary for a trial (for handler optimization).

        DENY cascades: a DENY at any parent level blocks everything below it.

        Returns one of:

        # Trial-level DENY: user has no access to anything in this trial
        {"broad_access": False, "accessible_modules": [], "accessible_deliverables": [], "accessible_sections": []}

        # Owner with broad access (no trial DENY), may have granular DENYs at module/deliverable/section
        {"broad_access": True, "denied_modules": [10, ...], "denied_deliverables": [100, ...], "denied_sections": [1000, ...]}

        # Non-owner with trial-level VIEW+ (no trial DENY)
        {"broad_access": True, "denied_modules": [], "denied_deliverables": [], "denied_sections": []}

        # Non-owner with only granular access
        {"broad_access": False, "accessible_modules": [10, ...], "accessible_deliverables": [100, ...], "accessible_sections": [1000, ...]}
        """
        perms = await self._load_trial(user_id, org_id, trial_id)

        # Check trial-level DENY first — blocks everyone including owners
        trial_key = f"trial:{trial_id}"
        trial_level = AccessLevel(perms.explicit.get(trial_key, AccessLevel.NONE.value))
        if trial_level == AccessLevel.DENY:
            return {
                "broad_access": False,
                "accessible_modules": [],
                "accessible_deliverables": [],
                "accessible_sections": [],
            }

        # Collect granular DENYs at module/deliverable/section (used for both owner + non-owner)
        denied_modules: List[int] = []
        denied_deliverables: List[int] = []
        denied_sections: List[int] = []
        accessible_modules: List[int] = []
        accessible_deliverables: List[int] = []
        accessible_sections: List[int] = []

        for key, level_val in perms.explicit.items():
            level = AccessLevel(level_val)
            if key.startswith("module:"):
                mid = int(key[7:])
                if level == AccessLevel.DENY:
                    denied_modules.append(mid)
                elif level >= AccessLevel.VIEW:
                    accessible_modules.append(mid)
            elif key.startswith("deliv:"):
                did = int(key[6:])
                if level == AccessLevel.DENY:
                    denied_deliverables.append(did)
                elif level >= AccessLevel.VIEW:
                    accessible_deliverables.append(did)
            elif key.startswith("section:"):
                sid = int(key[8:])
                if level == AccessLevel.DENY:
                    denied_sections.append(sid)
                elif level >= AccessLevel.VIEW:
                    accessible_sections.append(sid)

        # Owner (no trial-level DENY): broad access, but granular DENYs still apply
        if perms.is_owner:
            return {
                "broad_access": True,
                "denied_modules": denied_modules,
                "denied_deliverables": denied_deliverables,
                "denied_sections": denied_sections,
            }

        # Non-owner with trial-level VIEW+: broad access, granular DENYs apply
        if trial_level >= AccessLevel.VIEW:
            return {
                "broad_access": True,
                "denied_modules": denied_modules,
                "denied_deliverables": denied_deliverables,
                "denied_sections": denied_sections,
            }

        # Non-owner — only granular access (module/deliverable/section grants)
        # Exclude any that have a DENY cascading over them from a parent
        # (parent DENY filtering is handled at query time via _resolve_effective;
        # here we only list what is explicitly accessible at each level)
        return {
            "broad_access": False,
            "accessible_modules": accessible_modules,
            "accessible_deliverables": accessible_deliverables,
            "accessible_sections": accessible_sections,
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Public: Trial list (for dashboard)
    # ──────────────────────────────────────────────────────────────────────────

    async def get_accessible_trial_ids(
        self, user_id: int, org_id: int, module_uq_id: ModuleType
    ) -> List[int]:
        """
        Get list of all trial IDs user has VIEW+ access to for a specific module type.

        Discovers trials from all grant tables + owner status, scoped to module_uq_id,
        then excludes any trial where the user has an active trial-level DENY
        (user direct or via team membership). DENY cascades: even owners are excluded.
        """
        cache_key = f"access:user:{user_id}:{org_id}:trials:{module_uq_id.value}"
        await self._ensure_redis()
        if self.redis:
            try:
                cached = await self.redis.get(cache_key)
                if cached:
                    return json.loads(cached.decode())
            except Exception:
                pass

        # Single UNION ALL: every arm selects trial_id and already enforces module_uq_id,
        # so broad-access (owner/trial-level) and granular (module/deliverable/section)
        # grants are resolved in one DB round-trip.
        result = await self.db.execute(
            union_all(
                # Owner → inner-join to module confirms the module exists & is the right type
                select(MyTrialUser.trial_id)
                .join(MyTrialModule, MyTrialModule.trial_id == MyTrialUser.trial_id)
                .where(
                    MyTrialUser.user_id == user_id,
                    MyTrialUser.org_id == org_id,
                    MyTrialUser.is_owner == True,
                    MyTrialUser.is_active == True,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # User trial-level grant → inner-join to module
                select(MyTrialUserTrialAccess.trial_id)
                .join(MyTrialModule, MyTrialModule.trial_id == MyTrialUserTrialAccess.trial_id)
                .where(
                    MyTrialUserTrialAccess.user_id == user_id,
                    MyTrialUserTrialAccess.org_id == org_id,
                    MyTrialUserTrialAccess.is_active == True,
                    MyTrialUserTrialAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # Team trial-level grant → inner-join to module
                select(MyTrialTeamTrialAccess.trial_id)
                .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamTrialAccess.team_id)
                .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamTrialAccess.team_id)
                .join(MyTrialModule, MyTrialModule.trial_id == MyTrialTeamTrialAccess.trial_id)
                .where(
                    MyTrialTeamMember.user_id == user_id,
                    MyTrialTeamMember.org_id == org_id,
                    MyTrialTeamMember.is_active == True,
                    MyTrialTeam.is_active == True,
                    MyTrialTeamTrialAccess.is_active == True,
                    MyTrialTeamTrialAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # User module-level grant
                select(MyTrialModule.trial_id)
                .join(MyTrialUserModuleAccess, MyTrialUserModuleAccess.module_id == MyTrialModule.id)
                .where(
                    MyTrialUserModuleAccess.user_id == user_id,
                    MyTrialUserModuleAccess.org_id == org_id,
                    MyTrialUserModuleAccess.is_active == True,
                    MyTrialUserModuleAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # Team module-level grant
                select(MyTrialModule.trial_id)
                .join(MyTrialTeamModuleAccess, MyTrialTeamModuleAccess.module_id == MyTrialModule.id)
                .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamModuleAccess.team_id)
                .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamModuleAccess.team_id)
                .where(
                    MyTrialTeamMember.user_id == user_id,
                    MyTrialTeamMember.org_id == org_id,
                    MyTrialTeamMember.is_active == True,
                    MyTrialTeam.is_active == True,
                    MyTrialTeamModuleAccess.is_active == True,
                    MyTrialTeamModuleAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # User deliverable-level grant
                select(MyTrialDeliverable.trial_id)
                .join(MyTrialUserDeliverableAccess, MyTrialUserDeliverableAccess.deliverable_id == MyTrialDeliverable.id)
                .join(MyTrialModule, MyTrialModule.id == MyTrialDeliverable.module_id)
                .where(
                    MyTrialUserDeliverableAccess.user_id == user_id,
                    MyTrialUserDeliverableAccess.org_id == org_id,
                    MyTrialUserDeliverableAccess.is_active == True,
                    MyTrialUserDeliverableAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # Team deliverable-level grant
                select(MyTrialDeliverable.trial_id)
                .join(MyTrialTeamDeliverableAccess, MyTrialTeamDeliverableAccess.deliverable_id == MyTrialDeliverable.id)
                .join(MyTrialModule, MyTrialModule.id == MyTrialDeliverable.module_id)
                .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamDeliverableAccess.team_id)
                .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamDeliverableAccess.team_id)
                .where(
                    MyTrialTeamMember.user_id == user_id,
                    MyTrialTeamMember.org_id == org_id,
                    MyTrialTeamMember.is_active == True,
                    MyTrialTeam.is_active == True,
                    MyTrialTeamDeliverableAccess.is_active == True,
                    MyTrialTeamDeliverableAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # User section-level grant
                select(MyTrialSection.trial_id)
                .join(MyTrialUserSectionAccess, MyTrialUserSectionAccess.section_id == MyTrialSection.id)
                .join(MyTrialDeliverable, MyTrialDeliverable.id == MyTrialSection.deliverable_id)
                .join(MyTrialModule, MyTrialModule.id == MyTrialDeliverable.module_id)
                .where(
                    MyTrialUserSectionAccess.user_id == user_id,
                    MyTrialUserSectionAccess.org_id == org_id,
                    MyTrialUserSectionAccess.is_active == True,
                    MyTrialUserSectionAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
                # Team section-level grant
                select(MyTrialSection.trial_id)
                .join(MyTrialTeamSectionAccess, MyTrialTeamSectionAccess.section_id == MyTrialSection.id)
                .join(MyTrialDeliverable, MyTrialDeliverable.id == MyTrialSection.deliverable_id)
                .join(MyTrialModule, MyTrialModule.id == MyTrialDeliverable.module_id)
                .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamSectionAccess.team_id)
                .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamSectionAccess.team_id)
                .where(
                    MyTrialTeamMember.user_id == user_id,
                    MyTrialTeamMember.org_id == org_id,
                    MyTrialTeamMember.is_active == True,
                    MyTrialTeam.is_active == True,
                    MyTrialTeamSectionAccess.is_active == True,
                    MyTrialTeamSectionAccess.access_level >= AccessLevel.VIEW,
                    MyTrialModule.module_uq_id == module_uq_id,
                    MyTrialModule.is_active == True,
                ),
            )
        )
        trial_ids = list({row[0] for row in result.fetchall()})

        # Remove trials where the user has an active trial-level DENY
        # (DENY cascades — even owners are blocked). Use a second small query
        # scoped to the discovered trial_ids so we avoid touching unrelated rows.
        if trial_ids:
            denied_trial_ids = await self._fetch_trial_level_deny_ids(user_id, org_id, trial_ids)
            if denied_trial_ids:
                trial_ids = [tid for tid in trial_ids if tid not in denied_trial_ids]

        # Cache trial list
        if self.redis:
            try:
                await self.redis.setex(cache_key, self.CACHE_TTL, json.dumps(trial_ids))
            except Exception:
                pass

        return trial_ids

    # ──────────────────────────────────────────────────────────────────────────
    # Public: Cache invalidation
    # ──────────────────────────────────────────────────────────────────────────

    async def invalidate_user_cache(
        self, user_id: int, org_id: int, trial_id: Optional[int] = None
    ) -> None:
        """
        Invalidate user's permission cache.
        
        If trial_id provided: invalidate only that trial (granular).
        If trial_id is None: invalidate all trials (global).
        """
        await self._ensure_redis()
        if not self.redis:
            return
        
        try:
            if trial_id is not None:
                # Granular: single trial (hierarchical + stages) + all module trial lists
                # Delete one key at a time — Redis Cluster requires each DEL to be a single key
                # because keys in different slots cannot be deleted in one command.
                await self.redis.delete(f"access:user:{user_id}:{org_id}:trial:{trial_id}")
                for key in await self._scan_keys(f"access:user:{user_id}:{org_id}:trial:{trial_id}:stages:*"):
                    await self.redis.delete(key)
                # Delete trial-list keys directly by name (avoids SCAN missing keys on other
                # cluster nodes) — one delete per module type to stay cluster-safe.
                for m in ModuleType:
                    await self.redis.delete(f"access:user:{user_id}:{org_id}:trials:{m.value}")
            else:
                # Global: all trials + all stages + all module trial lists
                for key in await self._scan_keys(f"access:user:{user_id}:{org_id}:trial:*"):
                    await self.redis.delete(key)
                for m in ModuleType:
                    await self.redis.delete(f"access:user:{user_id}:{org_id}:trials:{m.value}")
        except Exception as e:
            pass

    async def invalidate_org_cache(self, org_id: int) -> None:
        """
        Invalidate org-level cache (for admin queries).
        Call when trials are added/removed from org.
        """
        await self._ensure_redis()
        if not self.redis:
            return
        
        try:
            await self.redis.delete(f"access:org:{org_id}:trials")
        except Exception:
            pass

    async def invalidate_stage_cache(
        self, user_id: int, org_id: int, trial_id: int, section_id: Optional[int] = None
    ) -> None:
        """
        Invalidate stage permission cache.
        
        If section_id provided: invalidate only that section's stages.
        If section_id is None: invalidate all stages in that trial.
        """
        await self._ensure_redis()
        if not self.redis:
            return
        
        try:
            if section_id is not None:
                # Granular: single section
                await self.redis.delete(f"access:user:{user_id}:{org_id}:trial:{trial_id}:stages:{section_id}")
            else:
                # All stages in trial — delete one at a time for Redis Cluster compatibility
                for key in await self._scan_keys(f"access:user:{user_id}:{org_id}:trial:{trial_id}:stages:*"):
                    await self.redis.delete(key)
        except Exception:
            pass

    async def invalidate_team_cache(
        self, team_id: int, trial_id: Optional[int] = None
    ) -> None:
        """Invalidate cache for all team members"""
        await self._ensure_redis()
        if not self.redis:
            return
        
        try:
            result = await self.db.execute(
                select(MyTrialTeamMember.user_id, MyTrialTeamMember.org_id).where(
                    MyTrialTeamMember.team_id == team_id,
                    MyTrialTeamMember.is_active == True,
                )
            )
            for uid, oid in result.fetchall():
                await self.invalidate_user_cache(uid, oid, trial_id)
        except Exception:
            pass

    # ──────────────────────────────────────────────────────────────────────────
    # Private: Load trial permissions
    # ──────────────────────────────────────────────────────────────────────────

    async def _fetch_trial_level_deny_ids(
        self, user_id: int, org_id: int, trial_ids: List[int]
    ) -> Set[int]:
        """
        Return the set of trial_ids (from the given list) where the user has
        an active DENY at trial level — either user-direct or via any team membership.
        """
        from sqlalchemy import literal

        # User-direct trial-level DENY
        user_deny = (await self.db.execute(
            select(MyTrialUserTrialAccess.trial_id).where(
                MyTrialUserTrialAccess.user_id == user_id,
                MyTrialUserTrialAccess.org_id == org_id,
                MyTrialUserTrialAccess.trial_id.in_(trial_ids),
                MyTrialUserTrialAccess.access_level == AccessLevel.DENY,
                MyTrialUserTrialAccess.is_active == True,
            )
        )).scalars().all()

        # Team trial-level DENY (any team the user belongs to)
        team_deny = (await self.db.execute(
            select(MyTrialTeamTrialAccess.trial_id)
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamTrialAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamTrialAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialTeamTrialAccess.trial_id.in_(trial_ids),
                MyTrialTeamTrialAccess.access_level == AccessLevel.DENY,
                MyTrialTeamTrialAccess.is_active == True,
            )
        )).scalars().all()

        return set(user_deny) | set(team_deny)


    async def _load_trial(
        self, user_id: int, org_id: int, trial_id: int
    ) -> TrialPermissions:
        """
        Load permissions for a single trial.
        
        Order:
        1. Check Redis cache (shared across all containers)
        2. Load from DB (5 queries) and cache to Redis
        """
        # Check Redis cache
        cache_key = f"access:user:{user_id}:{org_id}:trial:{trial_id}"
        await self._ensure_redis()
        if self.redis:
            try:
                cached = await self.redis.get(cache_key)
                if cached:
                    data = json.loads(cached.decode())
                    return TrialPermissions(
                        is_owner=data["is_owner"],
                        explicit=data["explicit"],
                        module_meta={int(k): v for k, v in data["module_meta"].items()},
                        deliv_meta={int(k): v for k, v in data["deliv_meta"].items()},
                        section_meta={int(k): v for k, v in data["section_meta"].items()},
                    )
            except Exception:
                pass

        # Load from DB (5 queries)
        # 1. Owner status
        is_owner = await self._fetch_owner_status(user_id, trial_id)

        # 2-5. Permissions at all levels (4 UNION queries)
        raw_perms = await self._fetch_trial_perms(user_id, org_id, trial_id)
        explicit = {
            key: resolved.value
            for key, levels in raw_perms.items()
            if (resolved := self._resolve_perm_list(levels)) != AccessLevel.NONE
        }

        # Load parent metadata for this trial
        module_meta, deliv_meta, section_meta = await self._fetch_trial_meta(trial_id, explicit)

        perms = TrialPermissions(
            is_owner=is_owner,
            explicit=explicit,
            module_meta=module_meta,
            deliv_meta=deliv_meta,
            section_meta=section_meta,
        )

        # Cache in Redis (shared across all containers)
        if self.redis:
            try:
                await self.redis.setex(
                    cache_key,
                    self.CACHE_TTL,
                    json.dumps({
                        "is_owner": perms.is_owner,
                        "explicit": perms.explicit,
                        "module_meta": {str(k): v for k, v in perms.module_meta.items()},
                        "deliv_meta": {str(k): v for k, v in perms.deliv_meta.items()},
                        "section_meta": {str(k): v for k, v in perms.section_meta.items()},
                    }),
                )
            except Exception:
                pass

        return perms

    async def _fetch_owner_status(self, user_id: int, trial_id: int) -> bool:
        """Check if user is owner of trial (1 query)"""
        result = await self.db.execute(
            select(MyTrialUser.id).where(
                MyTrialUser.user_id == user_id,
                MyTrialUser.trial_id == trial_id,
                MyTrialUser.is_owner == True,
                MyTrialUser.is_active == True,
            ).limit(1)
        )
        return result.first() is not None

    async def _fetch_trial_perms(
        self, user_id: int, org_id: int, trial_id: int
    ) -> Dict[str, List[AccessLevel]]:
        """
        Fetch permission rows for one trial at all 4 levels (4 UNION queries).
        Returns dict mapping key → list of AccessLevel values.
        """
        raw: Dict[str, List[AccessLevel]] = {}

        def _add(key: str, level: AccessLevel) -> None:
            raw.setdefault(key, []).append(level)

        # Trial level
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserTrialAccess.trial_id,
                MyTrialUserTrialAccess.access_level,
            ).where(
                MyTrialUserTrialAccess.user_id == user_id,
                MyTrialUserTrialAccess.org_id == org_id,
                MyTrialUserTrialAccess.trial_id == trial_id,
                MyTrialUserTrialAccess.is_active == True,
            ),
            select(
                MyTrialTeamTrialAccess.trial_id,
                MyTrialTeamTrialAccess.access_level,
            )
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamTrialAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamTrialAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialTeamTrialAccess.trial_id == trial_id,
                MyTrialTeamTrialAccess.is_active == True,
            ),
        ))).all():
            _add(f"trial:{row[0]}", row[1])

        # Module level
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserModuleAccess.module_id,
                MyTrialUserModuleAccess.access_level,
            )
            .join(MyTrialModule, MyTrialModule.id == MyTrialUserModuleAccess.module_id)
            .where(
                MyTrialUserModuleAccess.user_id == user_id,
                MyTrialUserModuleAccess.org_id == org_id,
                MyTrialModule.trial_id == trial_id,
                MyTrialUserModuleAccess.is_active == True,
            ),
            select(
                MyTrialTeamModuleAccess.module_id,
                MyTrialTeamModuleAccess.access_level,
            )
            .join(MyTrialModule, MyTrialModule.id == MyTrialTeamModuleAccess.module_id)
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamModuleAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamModuleAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialModule.trial_id == trial_id,
                MyTrialTeamModuleAccess.is_active == True,
            ),
        ))).all():
            _add(f"module:{row[0]}", row[1])

        # Deliverable level
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserDeliverableAccess.deliverable_id,
                MyTrialUserDeliverableAccess.access_level,
            )
            .join(MyTrialDeliverable, MyTrialDeliverable.id == MyTrialUserDeliverableAccess.deliverable_id)
            .where(
                MyTrialUserDeliverableAccess.user_id == user_id,
                MyTrialUserDeliverableAccess.org_id == org_id,
                MyTrialDeliverable.trial_id == trial_id,
                MyTrialUserDeliverableAccess.is_active == True,
            ),
            select(
                MyTrialTeamDeliverableAccess.deliverable_id,
                MyTrialTeamDeliverableAccess.access_level,
            )
            .join(MyTrialDeliverable, MyTrialDeliverable.id == MyTrialTeamDeliverableAccess.deliverable_id)
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamDeliverableAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamDeliverableAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialDeliverable.trial_id == trial_id,
                MyTrialTeamDeliverableAccess.is_active == True,
            ),
        ))).all():
            _add(f"deliv:{row[0]}", row[1])

        # Section level
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserSectionAccess.section_id,
                MyTrialUserSectionAccess.access_level,
            )
            .join(MyTrialSection, MyTrialSection.id == MyTrialUserSectionAccess.section_id)
            .where(
                MyTrialUserSectionAccess.user_id == user_id,
                MyTrialUserSectionAccess.org_id == org_id,
                MyTrialSection.trial_id == trial_id,
                MyTrialUserSectionAccess.is_active == True,
            ),
            select(
                MyTrialTeamSectionAccess.section_id,
                MyTrialTeamSectionAccess.access_level,
            )
            .join(MyTrialSection, MyTrialSection.id == MyTrialTeamSectionAccess.section_id)
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamSectionAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamSectionAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialSection.trial_id == trial_id,
                MyTrialTeamSectionAccess.is_active == True,
            ),
        ))).all():
            _add(f"section:{row[0]}", row[1])

        return raw

    async def _fetch_trial_meta(
        self, trial_id: int, explicit: Dict[str, int]
    ) -> Tuple[Dict[int, Dict], Dict[int, Dict], Dict[int, Dict]]:
        """
        Fetch parent metadata for module/deliverable/section IDs in explicit grants.
        Returns (module_meta, deliv_meta, section_meta).
        """
        module_meta = {}
        deliv_meta = {}
        section_meta = {}

        # Modules
        module_ids = [int(k[7:]) for k in explicit if k.startswith("module:")]
        if module_ids:
            rows = (await self.db.execute(
                select(
                    MyTrialModule.id,
                    MyTrialModule.trial_id,
                    MyTrialModule.module_uq_id,
                ).where(MyTrialModule.id.in_(module_ids))
            )).all()
            module_meta = {
                m_id: {
                    "trial_id": t_id,
                    "module_uq_id": mt.value if hasattr(mt, "value") else str(mt),
                }
                for m_id, t_id, mt in rows
            }

        # Deliverables
        deliv_ids = [int(k[6:]) for k in explicit if k.startswith("deliv:")]
        if deliv_ids:
            rows = (await self.db.execute(
                select(
                    MyTrialDeliverable.id,
                    MyTrialDeliverable.trial_id,
                    MyTrialDeliverable.module_id,
                    MyTrialModule.module_uq_id,
                )
                .join(MyTrialModule, MyTrialModule.id == MyTrialDeliverable.module_id)
                .where(MyTrialDeliverable.id.in_(deliv_ids))
            )).all()
            deliv_meta = {
                d_id: {
                    "trial_id": t_id,
                    "module_id": m_id,
                    "module_uq_id": mt.value if hasattr(mt, "value") else str(mt),
                }
                for d_id, t_id, m_id, mt in rows
            }

        # Sections
        section_ids = [int(k[8:]) for k in explicit if k.startswith("section:")]
        if section_ids:
            rows = (await self.db.execute(
                select(
                    MyTrialSection.id,
                    MyTrialSection.trial_id,
                    MyTrialSection.deliverable_id,
                    MyTrialDeliverable.module_id,
                    MyTrialModule.module_uq_id,
                )
                .join(MyTrialDeliverable, MyTrialDeliverable.id == MyTrialSection.deliverable_id)
                .join(MyTrialModule, MyTrialModule.id == MyTrialDeliverable.module_id)
                .where(MyTrialSection.id.in_(section_ids))
            )).all()
            section_meta = {
                s_id: {
                    "trial_id": t_id,
                    "deliverable_id": d_id,
                    "module_id": m_id,
                    "module_uq_id": mt.value if hasattr(mt, "value") else str(mt),
                }
                for s_id, t_id, d_id, m_id, mt in rows
            }

        return module_meta, deliv_meta, section_meta

    # ──────────────────────────────────────────────────────────────────────────
    # Private: Resolution logic
    # ──────────────────────────────────────────────────────────────────────────

    def _resolve_effective(
        self,
        perms: TrialPermissions,
        trial_id: int,
        module_id: Optional[int] = None,
        deliverable_id: Optional[int] = None,
        section_id: Optional[int] = None,
    ) -> AccessLevel:
        """
        Resolve effective access level.

        Two-pass logic — DENY cascades:
          Pass 1: scan the full chain (section → deliverable → module → trial).
                  If ANY level has DENY, return DENY immediately — no exceptions.
          Pass 2: return the most-specific non-DENY/non-NONE grant found.

        Example: section=MEMBER, module=DENY  →  DENY
        Example: trial=DENY, section=ADMIN    →  DENY
        Example: module=VIEW, section=ADMIN   →  ADMIN (most specific)
        """
        checks = []
        if section_id is not None:
            checks.append(f"section:{section_id}")
        if deliverable_id is not None:
            checks.append(f"deliv:{deliverable_id}")
        if module_id is not None:
            checks.append(f"module:{module_id}")
        checks.append(f"trial:{trial_id}")

        # Pass 1: DENY anywhere in the chain wins absolutely
        for key in checks:
            if key in perms.explicit:
                if AccessLevel(perms.explicit[key]) == AccessLevel.DENY:
                    return AccessLevel.DENY

        # Pass 2: most specific non-DENY grant
        for key in checks:
            if key in perms.explicit:
                level = AccessLevel(perms.explicit[key])
                if level != AccessLevel.NONE:
                    return level

        return AccessLevel.NONE

    @staticmethod
    def _resolve_perm_list(levels: List[AccessLevel]) -> AccessLevel:
        """
        Merge multiple permission grants for same entity.
        DENY wins. Otherwise take max.
        """
        if AccessLevel.DENY in levels:
            return AccessLevel.DENY
        non_deny = [lv for lv in levels if lv != AccessLevel.DENY]
        return max(non_deny) if non_deny else AccessLevel.NONE

    # ──────────────────────────────────────────────────────────────────────────
    # Private: Redis helpers
    # ──────────────────────────────────────────────────────────────────────────

    async def _ensure_redis(self) -> None:
        """Lazy-load Redis connection"""
        if self._redis_initialized:
            return
        self.redis = await get_redis_client()
        self._redis_initialized = True

    async def _scan_keys(self, pattern: str) -> List[bytes]:
        """
        Cluster-safe key scanning using SCAN instead of KEYS.
        KEYS is disabled on AWS ElastiCache cluster mode and is O(N) blocking.
        """
        keys: List[bytes] = []
        cursor = 0
        while True:
            cursor, batch = await self.redis.scan(cursor, match=pattern, count=100)
            keys.extend(batch)
            if cursor == 0:
                break
        return keys
