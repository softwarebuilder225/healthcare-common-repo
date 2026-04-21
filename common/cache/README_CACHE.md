# Common Redis Cache Guide

This directory contains shared cache utilities used by application repos. Keep
cache behavior predictable across repos: use stable key shapes, scope cached data
explicitly, invalidate only the affected cache families, and test key contracts.

## Available Patterns

### 1. Route Decorator Cache

Use `with_cache` for straightforward read-through caching of route handlers that
return `StandardResponse`.

```python
from common.cache.route_cache import with_cache
from common.models.api_models import ResponseStatus, StandardResponse


@router.get("/profiles/{profile_id}")
@with_cache(key="profile/info", invalidation_keys=["profile_id"], ttl=900)
async def get_profile(profile_id: str, db: DBSession):
    data = await load_profile(profile_id, db)
    return StandardResponse(
        status=ResponseStatus.SUCCESS,
        message="Profile loaded",
        data=data,
    )
```

Current key shape:

```text
profile/info:profile_id=abc:hash=12charmd5
```

The decorator:

- Gets the Redis client internally with `get_redis_client()`.
- Excludes common dependencies from key hashing: `db`, `redis`, `user_context`,
  `request`, `response`, and `background_tasks`.
- Includes invalidation key values as readable key components.
- Hashes all remaining parameters so pagination, filters, and sort options get
  distinct cache entries.
- Caches only responses whose `.status` value is `"success"`.
- Returns cached data as the deserialized JSON value.

Do not add a route-level Redis dependency just for `with_cache`; the decorator
does not require one.

Important compatibility note: in the current helper implementation, cache hits
may return a deserialized `dict` while cache misses return the original response
object. HTTP JSON output is usually the same, but wrappers or middleware that
expect `.status` or `.data` attributes can behave differently on cache hits.
Prefer rehydrating cached `StandardResponse` values in the helper before relying
on object attributes after `with_cache`.

### 2. Route Decorator Invalidation

Use `with_cache_invalidation` when a mutation route can extract the same entity
keys used by the matching read cache.

```python
from common.cache.route_cache import with_cache_invalidation
from common.models.api_models import ResponseStatus, StandardResponse


@router.put("/profiles/{profile_id}")
@with_cache_invalidation(keys=["profile/info"], invalidation_keys=["profile_id"])
async def update_profile(profile_id: str, form: UpdateProfileForm, db: DBSession):
    await save_profile(profile_id, form, db)
    return StandardResponse(
        status=ResponseStatus.SUCCESS,
        message="Profile updated",
        data={"profile_id": profile_id},
    )
```

Expected invalidation pattern:

```text
profile/info:profile_id=abc:*
```

The mutation should invalidate only after the underlying write succeeds. If the
implementation does not success-gate invalidation yet, add that behavior before
using the decorator on high-value or broad cache families.

### 3. Manual Entity Invalidation

Use `invalidate_cache_for_entities` when invalidation happens outside a decorator
or when the entity IDs are computed after the handler runs.

```python
from common.cache.route_cache import invalidate_cache_for_entities


await invalidate_cache_for_entities(
    keys=["profile/info", "profile/photos"],
    invalidation_params={"profile_id": profile_id},
    redis=redis,
)
```

This scans and deletes patterns shaped like:

```text
profile/info:profile_id=abc:*
profile/photos:profile_id=abc:*
```

The helper also accepts list values for single-parameter fan-out:

```python
await invalidate_cache_for_entities(
    keys=["profile/info"],
    invalidation_params={"profile_id": ["abc", "def"]},
    redis=redis,
)
```

If `invalidation_params` contains both list and non-list values, verify the
helper preserves every parameter in every generated pattern. A buggy
implementation can accidentally turn:

```python
{"profile_id": ["a", "b"], "org_id": "1"}
```

into broad patterns like `profile_id=a:*` and `profile_id=b:*`, dropping
`org_id=1`. The safe behavior is to generate complete combinations such as
`profile_id=a:org_id=1:*` and `profile_id=b:org_id=1:*`.

### 4. Redirect Cache

Use `with_redirect_cache` for routes that return `RedirectResponse`, such as QR
redirects.

```python
from common.cache.route_cache import with_redirect_cache


@router.get("/qr/{kitsa_id}")
@with_redirect_cache(key="profile/qr_redirect", invalidation_keys=["kitsa_id"], ttl=432000)
async def redirect_qr(kitsa_id: str, db: DBSession):
    target = await resolve_redirect(kitsa_id, db)
    return RedirectResponse(url=target, status_code=301)
```

Redirect caches should be invalidated when the identifier or destination changes.

### 5. Manual Cache-Aside

Use manual cache-aside when the cached payload needs compression, custom
serialization, a non-`StandardResponse` shape, per-request timeouts, or post-cache
enrichment.

```python
import hashlib
import json

from common.cache.redis_config import get_redis_client


CACHE_TTL = 600


def make_search_key(filters: dict, page: int, limit: int) -> str:
    key_data = json.dumps(
        {"filters": filters, "page": page, "limit": limit},
        sort_keys=True,
        default=str,
    )
    key_hash = hashlib.md5(key_data.encode()).hexdigest()[:16]
    return f"search/results:hash={key_hash}"


async def search_handler(form: SearchForm, db: DBSession):
    cache_key = make_search_key(form.filters, form.page, form.limit)
    redis = await get_redis_client()

    cached = None
    if redis:
        raw = await redis.get(cache_key)
        cached = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw) if raw else None

    if cached is None:
        cached = await query_shared_results(form, db)
        if redis:
            await redis.setex(cache_key, CACHE_TTL, json.dumps(cached, default=str).encode("utf-8"))

    # Add viewer-specific fields after reading the shared cache.
    if form.user_id:
        cached = await enrich_for_user(cached, form.user_id, db)

    return cached
```

Never store user-specific fields in a shared cache blob. Add user-specific fields
after cache reads, or include `user_id` in the key if the full payload is
user-specific.

## Key Design

Prefer readable prefixes plus deterministic hashes:

```text
{family}:{entity_key=value}:hash={params_hash}
{family}:hash={params_hash}
```

Examples:

```text
profile/info:profile_id=abc:hash=123456789abc
search/results:org_id=42:hash=123456789abc
reference/countries:hash=123456789abc
```

Rules:

- Use `/` to group cache families, for example `profile/info`.
- Use stable entity names such as `profile_id`, `user_id`, `org_id`, or
  `trial_id`.
- Put invalidation entity values before `hash=...`.
- Include all result-changing filters, pagination, sort options, and feature
  flags in the hashed portion.
- Do not include auth or dependency objects in the hashed portion.
- Do not use a `cache:` prefix unless the local Redis namespace requires it.
- Avoid ad hoc broad patterns such as `family:*` unless the cache family is truly
  global or the audit plan records the reason.
- Treat wildcard key families such as `profile/org/*` as Redis glob patterns.
  They can be useful for entity-wide invalidation, but they are subtle and must
  be covered by tests.

## Invalidation Rules

1. Cache writes and invalidations must use the same family and entity key names.
2. Mutations should invalidate only after a successful database change.
3. Prefer entity-scoped invalidation over whole-family invalidation.
4. If a mutation affects multiple entities, fan out over those entity IDs.
5. If a mutation changes global reference data, use an intentional family-wide
   helper or a documented `scan_iter` pattern.
6. If cached data depends on joined tables, the mutation matrix must include all
   writes to those tables.
7. If a cache key has no invalidator, the TTL must be short enough to be safe.
8. If an invalidation key has no matching writer, remove it or document it as a
   cross-service cache.
9. If a cache client factory supports multiple Redis or Valkey clusters, cache
   client instances by cluster identifier. A single global client can silently
   route calls for one cluster to another after the first initialization.
10. For high-traffic expensive caches, consider stampede protection. Without a
    lock or stale-while-revalidate strategy, many concurrent requests can hit the
    database at once after expiry.

## TTL Guidelines

Use shorter TTLs when invalidation is incomplete or data is user-facing and
volatile.

| Data shape | Starting TTL | Notes |
| --- | ---: | --- |
| Global reference data | 1 day to 7 days | Requires explicit family invalidation for admin changes. |
| Entity profile/detail | 15 minutes to 1 hour | Invalidate on profile update. |
| Lists and search results | 5 minutes to 30 minutes | Include filters, pagination, and sort in the key. |
| Social/feed-like data | 1 minute to 5 minutes | Prefer short TTL plus targeted invalidation. |
| Map/tile/large derived data | 1 hour to 7 days | Needs a documented source-data invalidation strategy. |
| Permission/access data | Minutes to days | Must have strong invalidation on access changes. |
| Redirects | 1 day to 5 days | Invalidate on identifier or target changes. |

## Choosing A Pattern

Use `with_cache` when:

- The handler returns `StandardResponse`.
- The result can be keyed from route/function parameters.
- The invalidation entity is obvious.
- The cached payload does not require post-cache user enrichment.

Use manual cache-aside when:

- The result is shared but needs viewer-specific enrichment.
- The payload is compressed, streamed, binary, or very large.
- The cache key requires custom normalized filter handling.
- You need custom timeout or fallback behavior.

Do not cache when:

- The response contains secrets, tokens, or user-private data without user
  isolation.
- The result changes too frequently and no safe invalidation exists.
- The endpoint is a mutation.
- The cost of incorrect stale data is higher than the saved database work.

## Testing Checklist

For every new cache family, add focused tests for:

- Cold miss calls the handler/query and writes the expected key.
- Warm hit skips the handler/query and returns cached data.
- Error responses are not cached.
- Each relevant mutation deletes the expected key pattern.
- Other entity keys remain untouched.
- Pagination/filter/sort variants share the same invalidation prefix but have
  different hashes.
- User-specific fields do not leak between users.
- Failed mutations do not invalidate caches.
- Cache-hit and cache-miss return shapes are compatible for downstream callers.
- List-valued invalidation params preserve all non-list params.
- Multiple Redis or Valkey client IDs do not share the wrong singleton client.

For manual cache-aside, use fake Redis tests that assert exact key shapes and
delete behavior. Avoid tests that only check that "some Redis call happened."

## Audit Checklist

When reviewing an existing repo, build a cache registry and mutation matrix.
Keep repo-specific findings in that repo's local docs or issue tracker; keep
this README focused on reusable cache rules.

Inventory cache reads, writes, and invalidations:

```bash
rg -n "@with_cache\\(|@with_cache_invalidation\\(|@with_redirect_cache\\(" .
rg -n "invalidate_cache_for_entities\\(|add_cache_for_entities\\(" .
rg -n "redis\\.get\\(|redis\\.setex\\(|scan_iter\\(|redis\\.delete\\(" .
rg -n "CACHE_TTL|cache_key|Cache HIT|Cache MISS|Invalidated" .
```

For each cache family, record:

| Cache family | Key pattern | Reader/writer | TTL | Scope | Source data | Invalidators | Risk |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| `example/family` | `example/family:entity_id=...:hash=...` | file:function | 900 | entity | tables/fields | mutation/helper | low/med/high |

For each mutation that changes cached source data, record:

| Mutation | Source data changed | Changed IDs | Affected cache families | Expected pattern | Success-gated? |
| --- | --- | --- | --- | --- | --- |
| `PUT /example/{id}` | `example.name` | `entity_id` | `example/detail` | `example/detail:entity_id={id}:*` | yes/no |

Common findings to look for:

- Broad `scan_iter` invalidation that should be entity-scoped.
- Invalidations that run after failed mutations.
- Cache families with writers but no readers.
- Invalidation keys with no matching cache writer.
- Long TTLs on derived data without source-data invalidation.
- Shared cache payloads containing user-specific fields.
- Documentation that no longer matches `route_cache.py`.
- Cache-hit and cache-miss return shapes that differ in ways downstream code can
  observe.
- Redis or Valkey client factories that ignore the requested cluster ID after
  first initialization.

## Common Deep-Audit Findings

Use this checklist when auditing a repo before adding more cache:

- Long-lived global caches with `invalidation_keys=[]` and no admin/source-data
  invalidator. Either add explicit family invalidation or shorten the TTL.
- Derived map, tile, search, or layer caches with multi-day TTLs and no
  invalidation on source table changes.
- Dead manual writes, where a helper writes a cache family that no read path ever
  checks.
- Relationship mutations that invalidate only one side of the relationship.
- Curation/admin/bulk routes that change cached source data but bypass route
  decorators.
- Engagement or counter updates that invalidate only the acting user's cache
  while accepting short-lived stale data for other viewers. This can be fine, but
  it must be documented as an intentional TTL tradeoff.
- Manual `scan_iter` blocks copied into route files instead of going through a
  named helper with tests.
