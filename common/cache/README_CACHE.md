# Redis Route-Level Caching Guide

## Overview

The `route_cache.py` module provides a general-purpose caching decorator for FastAPI routes. It supports:
- ✅ Read-through caching for GET requests
- ✅ Background cache updates (non-blocking)
- ✅ Automatic cache invalidation for mutations
- ✅ Configurable TTL per route
- ✅ Smart cache key generation with invalidation keys

## Quick Start

### 1. Basic Read-Through Cache

```python
from common.cache.route_cache import with_cache
from common.cache.redis_dependencies import RedisSession
from common.models.api_models import StandardResponse

@router.get("/endpoint")
@with_cache(key="my_endpoint", invalidation_keys=["user_id"])  # ttl defaults to 24 hours
async def my_endpoint(
    redis: RedisSession,  # ✅ REQUIRED for caching
    user_id: str,         # ✅ Used for cache invalidation
    param1: str,          # ✅ Included in cache key
    param2: int           # ✅ Included in cache key
):
    # Your handler logic
    return StandardResponse(status=ResponseStatus.SUCCESS, data={...})  # ✅ Required structure
```

**How it works:**
1. First request → Cache MISS → Execute handler → Store result (if status="success") → Return
2. Subsequent requests with same params → Cache HIT → Return cached result immediately
3. After TTL expires (24 hours default) → Cache MISS → Repeat cycle
4. Responses with status="error" are NOT cached
5. Cache key includes invalidation parameter values: `cache:my_endpoint:user_id=123:hash=abc123`

### 2. Cache Invalidation for Mutations

Automatically clear cache after POST/PUT/DELETE using the same API:

```python
from common.cache.route_cache import with_cache_invalidation

@router.post("/trials/update")
@with_cache_invalidation(keys=["site_trials"], invalidation_keys=["profile_id"])
async def update_trial(
    redis: RedisSession,  # ✅ REQUIRED
    profile_id: str,      # ✅ Extracted for invalidation pattern
    data: TrialUpdate
):
    # Handler logic - executes first
    result = update_trial_in_db(data)
    
    # Cache invalidation happens in background after return
    # Invalidates pattern: cache:site_trials:profile_id={profile_id}:*
    return StandardResponse(status=ResponseStatus.SUCCESS, data=result)
```

**Invalidation patterns:**
- Automatically built from `keys` and `invalidation_keys` parameters
- `keys=["site_trials"], invalidation_keys=["profile_id"]` with `profile_id="mayo-clinic"` 
  → Pattern: `cache:site_trials:profile_id=mayo-clinic:*`
- Only invalidates caches for the specific resource being updated

### 3. Combined Cache + Invalidation

```python
@router.put("/sites/{profile_id}/trials")
@with_cache_invalidation(keys=["site_trials", "site_detail"], invalidation_keys=["profile_id"])
@with_cache(key="site_trial_update", invalidation_keys=["profile_id"])
async def update_site_trials(
    redis: RedisSession,
    profile_id: str,  # ✅ Used for both caching and invalidation
    data: TrialUpdate
):
    # Both caching and invalidation applied
    # Invalidates: cache:site_trials:profile_id={profile_id}:*
    #              cache:site_detail:profile_id={profile_id}:*
    return StandardResponse(status=ResponseStatus.SUCCESS, data={...})
```

## Configuration Options

### `@with_cache` Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `key` | str | **required** | Identifier for cache keys (e.g., "site_trials") |
| `invalidation_keys` | List[str] | **required** | Parameters to extract for cache invalidation (e.g., ["profile_id"]) |
| `ttl` | int | 86400 (24 hours) | Time to live in seconds |
| `enabled` | bool | True | Whether caching is enabled |

**Note:** Decorator automatically:
- **Raises TypeError** if response doesn't have `.status` attribute
- Embeds invalidation key values in cache key structure: `cache:{key}:{inv_key=value}:hash={params}`
- Includes remaining function parameters in hashed portion
- Excludes `db`, `redis`, `user_context`, `request`, `response`, `background_tasks
- Excludes `db`, `redis`, `user_context`, `request`, `response` from cache key
- Updates cache in background (non-blocking)

### `@with_cache_invalidation` Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `keys` | List[str] | **required** | Cache key identifiers to invalidate (e.g., ["site_trials", "site_qa"]) |
| `enabled` | bool | True | Whether cache invalidation is enabled |
| `invalidation_keys` | List[str] | **required** | Parameters to extract for building invalidation pattern (e.g., ["profile_id"]) |

**How it works:**
- Extracts values from function parameters matching `invalidation_keys`
- Builds pattern: `cache:{key}:{inv_key1=val1}:{inv_key2=val2}:*`
- Example: `keys=["site_trials"], invalidation_keys=["profile_id"]` with `profile_id="mayo-clinic"`
  → Invalidates: `cache:site_trials:profile_id=mayo-clinic:*`

## Cache Key Generation

Cache keys are **automatically generated** with a two-part structure:

**Structure:** `cache:{key}:{invalidation_keys}:hash={params_hash}`

**Example:**
```python
@with_cache(key="site_trials", invalidation_keys=["profile_id"])
async def get_trials(
    redis: RedisSession,    # ❌ Excluded
    db: DBSession,          # ❌ Excluded
    profile_id: str,        # ✅ Extracted to invalidation part
    page: int = 0,          # ✅ Hashed in params
    limit: int = 10         # ✅ Hashed in params
):
    pass
```

**Generated cache key:** `cache:site_trials:profile_id=mayo-clinic:hash=a1b2c3d4`
- `site_trials` = key identifier
- `profile_id=mayo-clinic` = invalidation key values (enables precise invalidation)
- `hash=a1b2c3d4` = MD5 hash of remaining params `{"page": 0, "limit": 10}`

**Benefits:**
- Same parameters → same cache key
- Different parameters → different cache key
- **Precise invalidation:** Pattern `cache:site_trials:profile_id=mayo-clinic:*` only invalidates mayo-clinic's caches
- Other sites' caches remain intact

## Real-World Examples

### Example 1: Site Detail Trials (Current Implementation)

```python
@sites_router.get("/detail/trials")
@with_cache(key="site_trials", invalidation_keys=["profile_id"], ttl=1800)  # 30 minutes
async def site_detail_trials(
    db: DBSession,
    redis: RedisSession,
    profile_id: str,
    page: int = 0,
    limit: int = 10,
    sort_by: str = "start_date",
    sort_dir: str = "desc"
):
    result = await handler_site_detail_trials(request, db)
    # Must return StandardResponse(status=ResponseStatus.SUCCESS, ...)
    return result
    return await handler_site_detail_trials(request, db)
```

**Cache key example:** `cache:site_trials:profile_id=mayo-clinic:hash=f3a8b9c1`

### Example 2: Site Updates with Invalidation

```python
@manage_sites_router.post("/trials/add")
@with_cache_invalidation(keys=["site_trials"], invalidation_keys=["profile_id"])
async def add_site_trial(
    form: AddSiteTrialForm,  # Contains profile_id
    db: DBSession,
    redis: RedisSession
):
    # After successful execution, invalidates:
    # cache:site_trials:profile_id={form.profile_id}:*
    return await handler_trial_addition(form, db)

@manage_sites_router.put("/qa/{profile_id}")
@with_cache_invalidation(keys=["site_qa", "site_detail_info"], invalidation_keys=["profile_id"])
async def update_site_qa(
    profile_id: str,
    qa_data: UpdateSiteQAForm,
    db: DBSession,
    redis: RedisSession
):
    # Invalidates both site_qa and site_detail_info caches
    # for the specific profile_id only
    return await handler_update_site_qa(qa_data, db)
```

### Example 3: Team Members with Query Parameter for Invalidation

```python
@manage_sites_router.put("/team-members/{member_id}")
@with_cache_invalidation(keys=["site_team_members"], invalidation_keys=["profile_id"])
async def update_site_team_member(
    member_id: int,
    update_data: UpdateSiteMemberForm,
    db: DBSession,
    redis: RedisSession,
    profile_id: str = Query(..., description="Profile ID of the site")  # ✅ For cache invalidation
):
    # Even though route uses member_id, we pass profile_id for precise invalidation
    # Invalidates: cache:site_team_members:profile_id={profile_id}:*
   Monitoring & Debuggingm common.cache.route_cache import cache_stats

print(cache_stats)  # Cache Stats - Hits: 150, Misses: 50, Hit Rate: 75.00%
```

### Enable Debug Logging

```python
import logging
logging.getLogger('common.cache.route_cache').setLevel(logging.DEBUG)
```

## Best Practices

### ✅ DO

1. **Always add `redis: RedisSession` parameter** to cached routes
2. **Always specify `invalidation_keys`** parameter - it's mandatory for `@with_cache`
3. **Use descriptive `key` values** (e.g., "site_trials", not "st")
4. **Set appropriate TTL** based on data change frequency (default: 3 hours)
5. **Use consistent invalidation keys** across related GET and mutation endpoints
6. **Return `StandardResponse` or objects with `.status` attribute**
7. **Include identifying parameters** (e.g., `profile_id`, `user_id`) in function signature
8. **Use same `invalidation_keys` in both `@with_cache` and `@with_cache_invalidation`** for precise invalidation

### ❌ DON'T

1. **Don't forget `redis: RedisSession` parameter** - caching will silently fail
2. **Don't forget `invalidation_keys` parameter** - it's required
3. **Don't use different invalidation keys** between cache and invalidation decorators
4. **Don't return plain dicts without `.status` attribute**
5. **Don't cache sensitive data** without user isolation (missing `user_id` in invalidation_keys)
6. **Don't use broad invalidation patterns** - use precise invalidation_keys instead
7. **Don't forget to add pagination params** if endpoint supports pagination

## Critical Implementation Requirements

### 1. Function Signature Design

**Invalidation keys must match between cache and invalidation decorators** for precise cache clearing:

✅ **Correct - Matching invalidation keys:**
```python
@sites_router.get("/detail/trials")
@with_cache(key="site_trials", invalidation_keys=["profile_id"])  # ✅ Uses profile_id
async def get_site_trials(
    redis: RedisSession,
    profile_id: str,  # ✅ Included in cache key structure
    page: int = 0
):
    pass
INFO)
```

**Log messages you'll see:**
- `Cache HIT: cache:site_trials:profile_id=mayo-clinic:hash=abc123` - Data served from cache
- `Cache MISS: cache:site_trials:profile_id=mayo-clinic:hash=abc123` - Computing fresh data
- `Cached data for cache:site_trials:... (TTL: 86400s)` - Successfully stored in cache
- `Invalidated 5 cache keys matching pattern: cache:site_trials:profile_id=mayo-clinic:*` - Cache cleared
- `CACHE ERROR in 'my_handler': Handler must return StandardResponse...` - Validation errornage_sites_router.post("/trials/add")
@with_cache_invalidation(keys=["site_trials"], invalidation_keys=["profile_id"])  # ✅ Same keys
async def add_trial(24 hours)
5. **Use consistent invalidation keys** across related GET and mutation endpoints
6. **Must return `StandardResponse(status=ResponseStatus.SUCCESS, ...)`** - decorator raises TypeError otherwise
    data: TrialData
):
    pass
```

**Result:** Adding a trial for `profile_id="mayo-clinic"` invalidatbe skipped
2. **Don't forget `invalidation_keys` parameter** - it's required
3. **Don't use different invalidation keys** between cache and invalidation decorators
4. **Don't return plain dicts** - will raise TypeError (must be StandardResponse)
@with_cache(key="site_trials", invalidation_keys=["site_id"])  # ❌ Uses site_id
async def get_site_trials(redis: RedisSession, site_id: int, ...):
    pass

@with_cache_invalidation(keys=["site_trials"], invalidation_keys=["profile_id"])  # ❌ Uses profile_id
async def add_trial(redis: RedisSession, profile_id: str, ...):
    pass
```

**Result:** Cache invalidation fails because keys don't match (`site_id` vs `profile_id`).

### 2. Response Structure Requirements

The decorator **only caches responses with `status="success"`** and requires responses to have a `.status` attribute:

✅ **Correct - StandardResponse:**
```python
from common.models.api_models import StandardResponse, ResponseStatus

@with_cache(key="my_endpoint", invalidation_keys=[])
async def my_endpoint(redis: RedisSession, ...):
    return StandardResponse(
        status=ResponseStatus.SUCCESS,  # ✅ Will be cached
        data={"results": [...]}
    )
```

✅ **Correct - Custom class with .status:**
```python
class MyResponse:
    def __init__(self, status, data):
        self.status = status
        self.data = data

@with_cache(key="my_endpoint")
async def my_endpoint(redis: RedisSession, ...):
    return MyResponse(status="success", data={...})  # ✅ Will be cached
```

❌ **Wrong - Plain dict:**
```python
@with_cache(key="my_endpoint")
async def my_endpoint(redis: RedisSession, ...):
    return {"status": "success", "data": {...}}  # ❌ ERROR: no .status attribute
```

❌ **Wrong - Error responses:**
```python
@with_cache(key="my_endpoint")
async def my_endpoint(redis: RedisSession, ...):
    return StandardResponse(
        status="error",  # ❌ NOT cached (only success cached)
        message="Something went wrong"
    )
```

### 3. Parameter Types Handled

The cache decorator works with **all FastAPI parameter types**:

```python
from fastapi import Query, Path, Body, Form
❌ **Wrong - Plain dict:**
```python
@with_cache(key="my_endpoint", invalidation_keys=[])
async def my_endpoint(redis: RedisSession, ...):
    return {"status": "success", "data": {...}}  # ❌ TypeError
    # All parameters above are included in cache key
    # Same values = same cache, regardless of source (path/query/body/form)
    pass
```

## TTL Guidelines

| Data Type | Recommended TTL | Reasoning |
|-----------|-----------------|-----------|
| Static content (e.g., featured sites) | 3600s (1 hour) | Changes infrequently |
| Trial lists | 1800s (30 min) | Moderate change rate |
| Site details | 900s (15 min) | May update frequently |
| Search results | 600s (10 min) | Personalized/varied |
| Real-time data | 60s (1 min) | Changes constantly |
 (not cached but allowed):**
```python
@with_cache(key="my_endpoint", invalidation_keys=[])
async def my_endpoint(redis: RedisSession, ...):
    return StandardResponse(
        status=ResponseStatus.ERROR,  # ❌ NOT cached (only status="success"
2. ✓ Verify Redis is running and connected
3. ✓ Check logs for serialization errors
4. ✓ Ensure response is serializable (no Response objects)

### Cache not invalidating?

1. ✓ Verify invalidation patterns match cache keys
2. ✓ Check Redis SCAN permissions
3. ✓ Review logs for invalidation errors
4. ✓ Test pattern matching with `redis.keys("cache:*")`

### Performance issues?, invalidation_keys=["category"])
async def search(
    redis: RedisSession,
    # Path parameters
    category: str = Path(...),  # ✅ Used for invalidation
    
    # Query parameters  
    status: str = Query(None),
    page: int = Query(0),
    
    # Request body (Pydantic models)
    filters: SearchFilters = Body(...),
    
    # Form data
    keyword: str = Form(None)
):
    # All parameters above are included in cache key
    # Same values = same cache, regardless of source (path/query/body/form)
    return StandardResponse(status=ResponseStatus.SUCCESS, data={...})
    result = compute_result()
    await redis.setex(cache_key, TTL, result)
    return result
```

**After:**
```python86400s (24 hours) | Changes infrequently |
| Trial lists | 3600s (1 hour) | Moderate change rate |
| Site details | 1800s (30 min) | May update frequently |
| Search results | 900s (15 min) | Personalized/varied |
| Real-time data | 300s (5

## Integration with Existing Systems

Works seamlessly with:
- ✅ `StandardResponse` from `common.models.api_models`
- ✅ Pydantic models (auto-serialized)
- ✅ FastAPI `invalidation_keys` parameter is specified
3. ✓ Verify Redis is running and connected
4. ✓ Check logs for "Cache HIT/MISS" messages
5. ✓ Ensure handler returns `StandardResponse` with `.status` attribute
6. ✓ Check for TypeError exceptions in logs

---`invalidation_keys` match between `@with_cache` and `@with_cache_invalidation`
2. ✓ Check logs for "Invalidated X keys matching pattern: ..." messages
3. ✓ Verify Redis SCAN permissions
4. ✓ Ensure mutation endpoint has `redis: RedisSession` parameter
5. ✓ Test pattern manually: `redis.keys("cache:your_keyReview TTL settings - too short means more cache misses
2. ✓ Monitor cache key patterns in Redis
3. ✓ Check for excessive invalidation patterns
4. ✓ Ensure background tasks are not blockingkey="my_handler", invalidation_keys=["user_id"], ttl=TTL)
async def handler(form, db, redis):
    result = compute_result()
    return StandardResponse(status=ResponseStatus.SUCCESS, data=result)