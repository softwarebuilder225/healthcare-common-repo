"""
Permission Checker Service

Simple bulk-load design:
  1. On the first check_*() call, ALL permission rows for the user across ALL trials
     are loaded in exactly 5 DB queries (regardless of trial count or team membership).
  2. Every subsequent check_*() call is pure Python — zero DB queries.
  3. The loaded set is stored in Redis as a single key per user, TTL 7 days.
  4. Cache invalidation = delete one Redis key.

Resolution rules:
  • Trial owners     → automatic ADMIN on their trial, DENY does not apply.
  • Kitsa admins     → bypass at call-site via is_kitsa_admin param (not checked here).
  • DENY at any level in the hierarchy chain wins over all grants.
  • Most specific explicit grant wins (section > deliverable > module > trial).
  • No explicit grant at any level → NONE.
"""

import json
from typing import Optional, Dict, List, Tuple, Set

from sqlalchemy import select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from common.sqlalchemy_models.my_trials._main.enum import AccessLevel
from common.sqlalchemy_models.my_trials._main.my_trial_user_access import (
    MyTrialUser,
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
from common.sqlalchemy_models.my_trials._main.my_trial import (
    MyTrialModule,
    MyTrialDeliverable,
    MyTrialSection,
)
from common.cache.redis_session import get_redis_client


class PermissionChecker:
    """
    Per-request permission checker (instantiated fresh per request via FastAPI Depends).

    Call any check_*() method freely — all checks after the first share a
    single DB load (exactly 5 queries; zero DB queries thereafter).
    get_accessible_trial_ids_for_module() also calls _load() first, then uses
    1–2 small queries to resolve the module_type mapping.
    """

    CACHE_TTL = 604800  # 7 days

    def __init__(self, db: AsyncSession, redis=None):
        self.db = db
        self.redis = redis
        self._redis_initialized = redis is not None

        # Flat map of resolved explicit permissions for the loaded user.
        # Key:   "trial:{id}" | "module:{id}" | "deliv:{id}" | "section:{id}"
        # Value: AccessLevel (DENY-wins + max-grant already merged across user + teams)
        self._explicit: Dict[str, AccessLevel] = {}

        # Trial IDs where the user is an owner → always ADMIN, DENY does not apply.
        self._owner_trial_ids: Set[int] = set()

        # Set to True once _load() has run for this instance.
        self._loaded: bool = False

        # L1 cache for the module-type trial-list queries (separate concern).
        self._list_cache: Dict[str, List[int]] = {}

        # Parent metadata for all IDs in _explicit — populated by _load_parent_meta().
        # Enables get_accessible_trial_ids_for_module() to work from the snapshot with
        # 0 extra DB queries for granular (module/deliverable/section) grants.
        # module_id → {"trial_id": int, "module_type": str}
        self._module_meta: Dict[int, Dict] = {}
        # deliv_id → {"trial_id": int, "module_id": int, "module_type": str}
        self._deliv_meta: Dict[int, Dict] = {}
        # section_id → {"trial_id": int, "module_id": int, "deliv_id": int, "module_type": str}
        self._section_meta: Dict[int, Dict] = {}

    # ──────────────────────────────────────────────────────────────────────────
    # Public: per-component access checks
    # ──────────────────────────────────────────────────────────────────────────

    async def check_trial_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        required_level: AccessLevel = AccessLevel.VIEW,
    ) -> Tuple[bool, AccessLevel]:
        await self._load(user_id, org_id)
        if trial_id in self._owner_trial_ids:
            return (True, AccessLevel.ADMIN)
        level = self._resolve_effective(trial_id)
        return (level >= required_level, level)

    async def check_module_access(
        self,
        user_id: int,
        org_id: int,
        trial_id: int,
        module_id: int,
        required_level: AccessLevel = AccessLevel.VIEW,
    ) -> Tuple[bool, AccessLevel]:
        await self._load(user_id, org_id)
        if trial_id in self._owner_trial_ids:
            return (True, AccessLevel.ADMIN)
        level = self._resolve_effective(trial_id, module_id=module_id)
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
        await self._load(user_id, org_id)
        if trial_id in self._owner_trial_ids:
            return (True, AccessLevel.ADMIN)
        level = self._resolve_effective(trial_id, module_id, deliverable_id)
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
        await self._load(user_id, org_id)
        if trial_id in self._owner_trial_ids:
            return (True, AccessLevel.ADMIN)
        level = self._resolve_effective(trial_id, module_id, deliverable_id, section_id)
        return (level >= required_level, level)

    # ──────────────────────────────────────────────────────────────────────────
    # Public: preload (now just delegates to _load — kept for API compatibility)
    # ──────────────────────────────────────────────────────────────────────────

    async def preload_trial_permissions(
        self, user_id: int, org_id: int, trial_id: int
    ) -> None:
        """Warm the permission cache. _load() loads globally so trial_id is ignored."""
        await self._load(user_id, org_id)

    # ──────────────────────────────────────────────────────────────────────────
    # Public: bulk trial-list query — driven from the full snapshot
    # ──────────────────────────────────────────────────────────────────────────

    async def get_accessible_trial_ids_for_module(
        self,
        user_id: int,
        org_id: int,
        module_type: str,
        is_kitsa_admin: bool = False,
    ) -> List[int]:
        """
        Return all trial IDs where the user has VIEW+ access to a given module type.

        After _load() has run, the parent metadata (_module_meta, _deliv_meta,
        _section_meta) lets us resolve everything entirely in Python — zero extra DB
        queries.  All data (including trial-level and owner grants) is pre-fetched
        in _load_parent_meta() and stored in the Redis snapshot.

        Kitsa admin fast path uses its own cache key so stale per-user data is
        never returned to admin callers.

        Result cached under:
          Regular:     access:trials_for_module:{user_id}:{org_id}:{module_type}
          Kitsa admin: access:trials_for_module:admin:{org_id}:{module_type}
        """
        # ── Kitsa admin fast path — own cache key, checked first ─────────────
        if is_kitsa_admin:
            admin_key = f"access:trials_for_module:admin:{org_id}:{module_type}"
            if admin_key in self._list_cache:
                return list(self._list_cache[admin_key])
            await self._ensure_redis()
            if self.redis:
                try:
                    cached = await self.redis.get(admin_key)
                    if cached:
                        ids: List[int] = json.loads(cached.decode())
                        self._list_cache[admin_key] = ids
                        return ids
                except Exception:
                    pass
            result = await self.db.execute(
                select(MyTrialModule.trial_id).where(
                    MyTrialModule.module_type == module_type,
                    MyTrialModule.is_active == True,
                )
            )
            ids = list({row[0] for row in result.fetchall()})
            await self._store_list(admin_key, ids)
            return ids

        # ── Per-user path ─────────────────────────────────────────────────────
        cache_key = f"access:trials_for_module:{user_id}:{org_id}:{module_type}"

        if cache_key in self._list_cache:
            return list(self._list_cache[cache_key])

        await self._ensure_redis()
        if self.redis:
            try:
                cached = await self.redis.get(cache_key)
                if cached:
                    ids: List[int] = json.loads(cached.decode())
                    self._list_cache[cache_key] = ids
                    return ids
            except Exception:
                pass

        # Load full snapshot + parent meta (5 + 0–4 queries cold, 0 on Redis hit)
        await self._load(user_id, org_id)

        accessible: Set[int] = set()
        checked_trials: Set[int] = set()

        # ── Pure Python — all grants resolved from _module_meta / _deliv_meta /
        #    _section_meta.  _load_parent_meta() ensures trial-level + owner grants
        #    are also represented in _module_meta, so zero extra DB queries needed.

        for m_id, meta in self._module_meta.items():
            if meta["module_type"] != module_type:
                continue
            t_id = meta["trial_id"]
            if t_id in self._owner_trial_ids:
                accessible.add(t_id)
            elif self._resolve_effective(t_id, module_id=m_id) >= AccessLevel.VIEW:
                accessible.add(t_id)
            checked_trials.add(t_id)

        for d_id, meta in self._deliv_meta.items():
            if meta["module_type"] != module_type:
                continue
            t_id = meta["trial_id"]
            if t_id in checked_trials:
                continue
            m_id = meta["module_id"]
            if t_id in self._owner_trial_ids:
                accessible.add(t_id)
            elif self._resolve_effective(t_id, module_id=m_id, deliverable_id=d_id) >= AccessLevel.VIEW:
                accessible.add(t_id)
            checked_trials.add(t_id)

        for s_id, meta in self._section_meta.items():
            if meta["module_type"] != module_type:
                continue
            t_id = meta["trial_id"]
            if t_id in checked_trials:
                continue
            m_id, d_id = meta["module_id"], meta["deliv_id"]
            if t_id in self._owner_trial_ids:
                accessible.add(t_id)
            elif self._resolve_effective(t_id, module_id=m_id, deliverable_id=d_id, section_id=s_id) >= AccessLevel.VIEW:
                accessible.add(t_id)
            checked_trials.add(t_id)

        # Owner + trial-level grants are fully covered by Step 1:
        # _load_parent_meta() now eagerly adds ALL modules for owner/trial-level-grant
        # trials into _module_meta, so no extra DB query is ever needed here.

        final_ids = list(accessible)
        await self._store_list(cache_key, final_ids)
        return final_ids

    # ──────────────────────────────────────────────────────────────────────────
    # Public: cache invalidation
    # ──────────────────────────────────────────────────────────────────────────

    async def invalidate_user_cache(self, user_id: int, org_id: int, trial_id: int = None) -> None:
        """
        Invalidate all cached permissions for a user.
        Deletes the single bulk-load key plus any module-type list keys.
        trial_id param kept for API compatibility but is not used.
        """
        await self._ensure_redis()
        if not self.redis:
            return
        try:
            await self.redis.delete(f"access:{org_id}:{user_id}")
            # Also clear module-type trial-list keys for this user
            keys = await self.redis.keys(f"access:trials_for_module:{user_id}:{org_id}:*")
            if keys:
                await self.redis.delete(*keys)
        except Exception:
            pass

    async def invalidate_team_cache(self, team_id: int, trial_id: int = None) -> None:
        """Invalidate cache for all members of a team."""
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
                await self.invalidate_user_cache(uid, oid)
        except Exception:
            pass

    # ──────────────────────────────────────────────────────────────────────────
    # Private: bulk load — runs once per request instance
    # ──────────────────────────────────────────────────────────────────────────

    async def _load(self, user_id: int, org_id: int) -> None:
        """
        Load ALL explicit permissions for (user_id, org_id) across ALL trials.

        Query budget:
          1  – owner trial IDs
          4  – one UNION query per level (trial / module / deliverable / section)
               each covering user-direct AND team rows via JOIN through team members
          ─────────────────────────────────────────────────────────────────
          5 queries total, always — every check_*() after this = 0 queries.

        Result is cached in Redis as access:{org_id}:{user_id}.
        """
        if self._loaded:
            return
        self._loaded = True

        # Try Redis first
        await self._ensure_redis()
        if self.redis:
            try:
                cached = await self.redis.get(f"access:{org_id}:{user_id}")
                if cached:
                    data = json.loads(cached)
                    self._explicit = {k: AccessLevel(v) for k, v in data["explicit"].items()}
                    self._owner_trial_ids = set(data["owner_trial_ids"])
                    self._module_meta = {int(k): v for k, v in data.get("module_meta", {}).items()}
                    self._deliv_meta = {int(k): v for k, v in data.get("deliv_meta", {}).items()}
                    self._section_meta = {int(k): v for k, v in data.get("section_meta", {}).items()}
                    return
            except Exception:
                pass

        # Owner trials
        self._owner_trial_ids = {
            row[0] for row in (await self.db.execute(
                select(MyTrialUser.trial_id).where(
                    MyTrialUser.user_id == user_id,
                    MyTrialUser.is_owner == True,
                    MyTrialUser.is_active == True,
                )
            )).fetchall()
        }

        # Fetch and merge all perm rows (4 UNION queries, no separate team-IDs query)
        raw = await self._fetch_raw_perms(user_id, org_id)
        self._explicit = {
            key: resolved
            for key, levels in raw.items()
            if (resolved := self._resolve_perm_list(levels)) != AccessLevel.NONE
        }

        # Fetch parent metadata for granular grants (0–3 conditional queries)
        await self._load_parent_meta()

        # Cache in Redis
        if self.redis:
            try:
                await self.redis.setex(
                    f"access:{org_id}:{user_id}",
                    self.CACHE_TTL,
                    json.dumps({
                        "explicit": {k: v.value for k, v in self._explicit.items()},
                        "owner_trial_ids": list(self._owner_trial_ids),
                        "module_meta": {str(k): v for k, v in self._module_meta.items()},
                        "deliv_meta": {str(k): v for k, v in self._deliv_meta.items()},
                        "section_meta": {str(k): v for k, v in self._section_meta.items()},
                    }),
                )
            except Exception:
                pass

    async def _load_parent_meta(self) -> None:
        """
        Fetch parent chain + module_type metadata for every ID in _explicit.

        0–3 targeted queries, each only issued if that level has explicit grants:
          • module_ids in _explicit  → SELECT from my_trial_modules
          • deliv_ids  in _explicit  → SELECT + JOIN to get module_type
          • section_ids in _explicit → SELECT + JOIN to get module_type

        Stored in _module_meta, _deliv_meta, _section_meta.
        These enable get_accessible_trial_ids_for_module() to resolve module-type
        membership with ZERO extra DB queries for granular grants.
        """
        module_ids = [int(k[7:]) for k in self._explicit if k.startswith("module:")]
        if module_ids:
            rows = (await self.db.execute(
                select(MyTrialModule.id, MyTrialModule.trial_id, MyTrialModule.module_type)
                .where(MyTrialModule.id.in_(module_ids))
            )).all()
            self._module_meta = {
                m_id: {
                    "trial_id": t_id,
                    "module_type": mt.value if hasattr(mt, "value") else str(mt),
                }
                for m_id, t_id, mt in rows
            }

        deliv_ids = [int(k[6:]) for k in self._explicit if k.startswith("deliv:")]
        if deliv_ids:
            rows = (await self.db.execute(
                select(
                    MyTrialDeliverable.id,
                    MyTrialDeliverable.trial_id,
                    MyTrialDeliverable.module_id,
                    MyTrialModule.module_type,
                )
                .join(MyTrialModule, MyTrialModule.id == MyTrialDeliverable.module_id)
                .where(MyTrialDeliverable.id.in_(deliv_ids))
            )).all()
            self._deliv_meta = {
                d_id: {
                    "trial_id": t_id,
                    "module_id": m_id,
                    "module_type": mt.value if hasattr(mt, "value") else str(mt),
                }
                for d_id, t_id, m_id, mt in rows
            }

        section_ids = [int(k[8:]) for k in self._explicit if k.startswith("section:")]
        if section_ids:
            rows = (await self.db.execute(
                select(
                    MyTrialSection.id,
                    MyTrialSection.trial_id,
                    MyTrialSection.module_id,
                    MyTrialSection.deliverable_id,
                    MyTrialModule.module_type,
                )
                .join(MyTrialModule, MyTrialModule.id == MyTrialSection.module_id)
                .where(MyTrialSection.id.in_(section_ids))
            )).all()
            self._section_meta = {
                s_id: {
                    "trial_id": t_id,
                    "module_id": m_id,
                    "deliv_id": d_id,
                    "module_type": mt.value if hasattr(mt, "value") else str(mt),
                }
                for s_id, t_id, m_id, d_id, mt in rows
            }

        # Trial-level grants (owner trials + explicit trial:* entries):
        # Eagerly fetch ALL active modules for those trials so that
        # get_accessible_trial_ids_for_module() is pure Python with zero extra DB
        # queries after _load() completes — everything lives in _module_meta (and
        # therefore in the Redis snapshot).
        trial_ids_with_grants: Set[int] = set(self._owner_trial_ids)
        for k in self._explicit:
            if k.startswith("trial:"):
                trial_ids_with_grants.add(int(k[6:]))
        if trial_ids_with_grants:
            rows = (await self.db.execute(
                select(MyTrialModule.id, MyTrialModule.trial_id, MyTrialModule.module_type)
                .where(
                    MyTrialModule.trial_id.in_(trial_ids_with_grants),
                    MyTrialModule.is_active == True,
                )
            )).all()
            for m_id, t_id, mt in rows:
                # Upsert — may already be present from direct module grants above; that's fine
                self._module_meta[m_id] = {
                    "trial_id": t_id,
                    "module_type": mt.value if hasattr(mt, "value") else str(mt),
                }

    async def _fetch_raw_perms(
        self, user_id: int, org_id: int
    ) -> Dict[str, List]:
        """
        Fetch raw permission rows at all 4 levels for user + their teams.
        Uses one UNION query per level — user-direct rows UNION team rows
        (joined through MyTrialTeamMember). No separate team-IDs query needed.
        Always exactly 4 queries regardless of team membership.
        """
        raw: Dict[str, List] = {}

        def _add(key: str, level) -> None:
            raw.setdefault(key, []).append(level)

        # Trial level: user-direct UNION team (via team membership)
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserTrialAccess.trial_id.label("id"),
                MyTrialUserTrialAccess.access_level.label("access_level"),
            ).where(
                MyTrialUserTrialAccess.user_id == user_id,
                MyTrialUserTrialAccess.org_id == org_id,
                MyTrialUserTrialAccess.is_active == True,
            ),
            select(
                MyTrialTeamTrialAccess.trial_id.label("id"),
                MyTrialTeamTrialAccess.access_level.label("access_level"),
            )
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamTrialAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamTrialAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialTeamTrialAccess.is_active == True,
            ),
        ))).all():
            _add(f"trial:{row.id}", row.access_level)

        # Module level: user-direct UNION team
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserModuleAccess.module_id.label("id"),
                MyTrialUserModuleAccess.access_level.label("access_level"),
            ).where(
                MyTrialUserModuleAccess.user_id == user_id,
                MyTrialUserModuleAccess.org_id == org_id,
                MyTrialUserModuleAccess.is_active == True,
            ),
            select(
                MyTrialTeamModuleAccess.module_id.label("id"),
                MyTrialTeamModuleAccess.access_level.label("access_level"),
            )
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamModuleAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamModuleAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialTeamModuleAccess.is_active == True,
            ),
        ))).all():
            _add(f"module:{row.id}", row.access_level)

        # Deliverable level: user-direct UNION team
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserDeliverableAccess.deliverable_id.label("id"),
                MyTrialUserDeliverableAccess.access_level.label("access_level"),
            ).where(
                MyTrialUserDeliverableAccess.user_id == user_id,
                MyTrialUserDeliverableAccess.org_id == org_id,
                MyTrialUserDeliverableAccess.is_active == True,
            ),
            select(
                MyTrialTeamDeliverableAccess.deliverable_id.label("id"),
                MyTrialTeamDeliverableAccess.access_level.label("access_level"),
            )
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamDeliverableAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamDeliverableAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialTeamDeliverableAccess.is_active == True,
            ),
        ))).all():
            _add(f"deliv:{row.id}", row.access_level)

        # Section level: user-direct UNION team
        for row in (await self.db.execute(union_all(
            select(
                MyTrialUserSectionAccess.section_id.label("id"),
                MyTrialUserSectionAccess.access_level.label("access_level"),
            ).where(
                MyTrialUserSectionAccess.user_id == user_id,
                MyTrialUserSectionAccess.org_id == org_id,
                MyTrialUserSectionAccess.is_active == True,
            ),
            select(
                MyTrialTeamSectionAccess.section_id.label("id"),
                MyTrialTeamSectionAccess.access_level.label("access_level"),
            )
            .join(MyTrialTeamMember, MyTrialTeamMember.team_id == MyTrialTeamSectionAccess.team_id)
            .join(MyTrialTeam, MyTrialTeam.id == MyTrialTeamSectionAccess.team_id)
            .where(
                MyTrialTeamMember.user_id == user_id,
                MyTrialTeamMember.org_id == org_id,
                MyTrialTeamMember.is_active == True,
                MyTrialTeam.is_active == True,
                MyTrialTeamSectionAccess.is_active == True,
            ),
        ))).all():
            _add(f"section:{row.id}", row.access_level)

        return raw

    # ──────────────────────────────────────────────────────────────────────────
    # Private: pure-Python resolution
    # ──────────────────────────────────────────────────────────────────────────

    def _resolve_effective(
        self,
        trial_id: int,
        module_id: Optional[int] = None,
        deliverable_id: Optional[int] = None,
        section_id: Optional[int] = None,
    ) -> AccessLevel:
        """
        Walk the hierarchy chain (trial → module → deliverable → section).
        DENY at any ancestor level bubbles down.
        Most specific explicit grant wins (deepest level in chain).
        """
        chain: List[Tuple[str, int]] = [("trial", trial_id)]
        if module_id:
            chain.append(("module", module_id))
        if deliverable_id:
            chain.append(("deliv", deliverable_id))
        if section_id:
            chain.append(("section", section_id))

        # DENY at any level in the chain kills all access
        for kind, eid in chain:
            if self._explicit.get(f"{kind}:{eid}") == AccessLevel.DENY:
                return AccessLevel.DENY

        # Walk from most-specific to least-specific; return first explicit grant
        for kind, eid in reversed(chain):
            level = self._explicit.get(f"{kind}:{eid}")
            if level and level not in (AccessLevel.NONE, AccessLevel.DENY):
                return level

        return AccessLevel.NONE

    @staticmethod
    def _resolve_perm_list(perms: List) -> AccessLevel:
        """DENY-wins + max-grant resolution for a list of raw level values."""
        clean = []
        for p in perms:
            if p is None:
                continue
            clean.append(p.value if isinstance(p, AccessLevel) else str(p))
        if not clean:
            return AccessLevel.NONE
        if "deny" in clean:
            return AccessLevel.DENY
        return max(AccessLevel(v) for v in clean)

    # ──────────────────────────────────────────────────────────────────────────
    # Private: Redis helpers
    # ──────────────────────────────────────────────────────────────────────────

    async def _ensure_redis(self) -> None:
        if self._redis_initialized:
            return
        self._redis_initialized = True
        try:
            self.redis = await get_redis_client()
        except Exception:
            self.redis = None

    async def _store_list(self, cache_key: str, ids: List[int]) -> None:
        self._list_cache[cache_key] = ids
        if self.redis:
            try:
                await self.redis.setex(cache_key, self.CACHE_TTL, json.dumps(ids))
            except Exception:
                pass
