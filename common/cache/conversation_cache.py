"""
Redis-backed conversation cache.

Key schema:
  conv:{id}:meta      → Hash   (status, title, seq_counter, message_count,
                                 total_tokens, section_id, deliverable_id,
                                 user_id, agent_id)
  conv:{id}:messages  → Sorted Set (score = int, member = JSON-serialised
                                     message dict identical to the shape
                                     returned by get_messages_paginated)

SCORING STRATEGY
----------------
* Messages loaded from DB (warm_from_db) use the DB primary-key (id) as
  the Sorted-Set score.  DB primary keys are monotonically increasing, so
  this preserves insertion order.
* Messages written to Redis before DB persistence (new session messages) use
  scores starting at SESS_SCORE_OFFSET (10 billion), incremented by an
  atomic HINCRBY on seq_counter.  This guarantees new messages sort AFTER
  all historical DB messages with no possibility of collision.

  Historical   |  Session messages
  score 1…N    |  score 10_000_000_001, 10_000_000_002, …

* After a background DB persist completes, the messages sorted set is
  DELETED so the next access re-warms from DB with real primary-key scores
  (and real ``id`` values instead of None).

TTL: 7 days — extended on every write.

FAIL-SAFE CONTRACT
------------------
All public methods catch Redis exceptions, log a warning, and return a
safe sentinel value (None / [] / False) so the caller can transparently
fall back to the database.  No exception ever propagates to the caller.
"""

import json
import logging
import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Sorted-Set score for messages added during a live streaming session
# (before they are persisted to DB).  Must be larger than any realistic
# DB primary-key value so session messages always sort after history.
SESS_SCORE_OFFSET: int = 10_000_000_000

# Redis TTL for conversation keys (meta + messages)
CONV_TTL_SECONDS: int = 7 * 24 * 3600  # 7 days


# ---------------------------------------------------------------------------
# Message serialisation helper (usable outside this module)
# ---------------------------------------------------------------------------

def message_to_cache_dict(msg: Any) -> Dict[str, Any]:
    """
    Convert a ConversationMessage SQLAlchemy object to the same dict shape
    returned by get_messages_paginated, suitable for storing in Redis.

    If ``msg`` is already a dict it is returned unchanged.
    """
    if isinstance(msg, dict):
        return msg

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    return {
        "id": getattr(msg, "id", None),  # None until persisted to DB
        "type": "message",
        "role": msg.role,
        "content": msg.content,
        "message_type": msg.message_type,
        "created_at": (
            msg.created_at.isoformat()
            if getattr(msg, "created_at", None)
            else now_iso
        ),
        "token_count": msg.token_count,
        "metadata": msg.additional_metadata or {},
        "turn_group_id": msg.turn_group_id,
        "tool_name": msg.tool_name,
        "sequence_order": getattr(msg, "sequence_order", 0),
    }


# ---------------------------------------------------------------------------
# ConversationCache class
# ---------------------------------------------------------------------------

class ConversationCache:
    """
    Redis-backed store for conversation messages and metadata.

    Eliminates the split-source ordering problem (DB history + Redis stream
    buffer) on client reconnect by making the Redis Sorted Set the single
    ordered source of truth for the active session.

    Usage (all methods are fail-safe):
        cache = ConversationCache(redis_client)

        # Lazy warm on first access
        msgs = await cache.get_messages(conv_id, limit=50)
        if msgs is None:
            db_result = await get_messages_paginated(...)
            await cache.warm_from_db(conv_id, meta, db_result["messages"])
            msgs = db_result

        # Write user message to Redis before streaming (no DB write yet)
        await cache.add_message(conv_id, user_msg_dict)

        # After background DB commit, clear the messages cache so next
        # access re-warms from DB with real primary-key IDs.
        await cache.delete_messages(conv_id)
    """

    def __init__(self, redis_client, ttl_seconds: int = CONV_TTL_SECONDS):
        self._redis = redis_client
        self._ttl = ttl_seconds

    # ------------------------------------------------------------------
    # Key helpers
    # ------------------------------------------------------------------

    def _meta_key(self, conv_id: int) -> str:
        return f"{{conv:{conv_id}}}:meta"

    def _msg_key(self, conv_id: int) -> str:
        return f"{{conv:{conv_id}}}:messages"

    # ------------------------------------------------------------------
    # Meta operations
    # ------------------------------------------------------------------

    async def get_meta(self, conv_id: int) -> Optional[Dict[str, str]]:
        """Return the metadata hash as str→str, or None if not cached / error."""
        try:
            data = await self._redis.hgetall(self._meta_key(conv_id))
            if not data:
                return None
            return {
                (k.decode() if isinstance(k, bytes) else k):
                (v.decode() if isinstance(v, bytes) else v)
                for k, v in data.items()
            }
        except Exception as exc:
            logger.warning("ConversationCache.get_meta(%d): %s", conv_id, exc)
            return None

    async def set_meta(self, conv_id: int, **fields) -> bool:
        """Set / update fields in the metadata hash and refresh TTL."""
        try:
            str_fields = {k: str(v) for k, v in fields.items() if v is not None}
            if not str_fields:
                return True
            pipe = self._redis.pipeline()
            pipe.hset(self._meta_key(conv_id), mapping=str_fields)
            pipe.expire(self._meta_key(conv_id), self._ttl)
            await pipe.execute()
            return True
        except Exception as exc:
            logger.warning("ConversationCache.set_meta(%d): %s", conv_id, exc)
            return False

    async def update_status(self, conv_id: int, status: str) -> bool:
        """
        Update the status field ONLY if meta already exists.

        Does NOT create a new meta hash — that would produce an orphaned meta
        without message_count or messages, which get_messages() misinterprets
        as an empty conversation (false cache hit).
        """
        try:
            exists = await self._redis.exists(self._meta_key(conv_id))
            if not exists:
                return False  # Don't create orphaned meta
            return await self.set_meta(conv_id, status=status)
        except Exception as exc:
            logger.warning("ConversationCache.update_status(%d): %s", conv_id, exc)
            return False

    async def is_cached(self, conv_id: int) -> bool:
        """Return True if the meta key exists in Redis (i.e. conversation is warm)."""
        try:
            return bool(await self._redis.exists(self._meta_key(conv_id)))
        except Exception as exc:
            logger.warning("ConversationCache.is_cached(%d): %s", conv_id, exc)
            return False

    # ------------------------------------------------------------------
    # Sequence counter (private helpers)
    # ------------------------------------------------------------------

    async def _next_seq(self, conv_id: int) -> int:
        """Atomically increment and return the next session sequence score."""
        try:
            return int(await self._redis.hincrby(self._meta_key(conv_id), "seq_counter", 1))
        except Exception as exc:
            logger.warning("ConversationCache._next_seq(%d): %s", conv_id, exc)
            return -1

    async def _next_seq_bulk(self, conv_id: int, count: int) -> int:
        """Reserve ``count`` consecutive session scores; returns the first one."""
        try:
            last = int(await self._redis.hincrby(self._meta_key(conv_id), "seq_counter", count))
            return last - count + 1
        except Exception as exc:
            logger.warning("ConversationCache._next_seq_bulk(%d): %s", conv_id, exc)
            return -1

    # ------------------------------------------------------------------
    # Message operations
    # ------------------------------------------------------------------

    async def add_message(self, conv_id: int, message_data: Dict[str, Any]) -> bool:
        """Append a single message to the messages Sorted Set."""
        try:
            seq = await self._next_seq(conv_id)
            if seq < 0:
                return False
            member = json.dumps(message_data, default=str)
            pipe = self._redis.pipeline()
            pipe.zadd(self._msg_key(conv_id), {member: seq})
            pipe.expire(self._msg_key(conv_id), self._ttl)
            pipe.expire(self._meta_key(conv_id), self._ttl)
            await pipe.execute()
            return True
        except Exception as exc:
            logger.warning("ConversationCache.add_message(%d): %s", conv_id, exc)
            return False

    async def replace_message(self, conv_id: int, old_data: Dict[str, Any], new_data: Dict[str, Any]) -> bool:
        """Remove an existing member from the sorted set and add the replacement.

        Used when a part flushed during streaming is later promoted (e.g. AGENT_TEXT
        → AGENT_FINAL) so Redis reflects the final message_type and metadata.
        """
        try:
            old_member = json.dumps(old_data, default=str)
            seq = await self._next_seq(conv_id)
            if seq < 0:
                return False
            new_member = json.dumps(new_data, default=str)
            pipe = self._redis.pipeline()
            pipe.zrem(self._msg_key(conv_id), old_member)
            pipe.zadd(self._msg_key(conv_id), {new_member: seq})
            pipe.expire(self._msg_key(conv_id), self._ttl)
            await pipe.execute()
            return True
        except Exception as exc:
            logger.warning("ConversationCache.replace_message(%d): %s", conv_id, exc)
            return False

    async def add_messages_bulk(self, conv_id: int, messages: List[Dict[str, Any]]) -> bool:
        """Append multiple messages in one pipeline, preserving list order."""
        if not messages:
            return True
        try:
            first_seq = await self._next_seq_bulk(conv_id, len(messages))
            if first_seq < 0:
                return False
            members = {
                json.dumps(msg, default=str): first_seq + i
                for i, msg in enumerate(messages)
            }
            pipe = self._redis.pipeline()
            pipe.zadd(self._msg_key(conv_id), members)
            pipe.expire(self._msg_key(conv_id), self._ttl)
            pipe.expire(self._meta_key(conv_id), self._ttl)
            await pipe.execute()
            return True
        except Exception as exc:
            logger.warning("ConversationCache.add_messages_bulk(%d): %s", conv_id, exc)
            return False

    async def get_messages(
        self,
        conv_id: int,
        limit: int = 50,
        before_score: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Return messages in chronological order (oldest → newest).

        Returns:
            None — cache miss (conversation not warmed); caller should fall
                   back to DB and then call warm_from_db().
            dict — cache hit:
                   {"messages": [...], "has_more": bool,
                    "oldest_timestamp": str | None,
                    "conversation_id": conv_id}
        """
        try:
            msg_key = self._msg_key(conv_id)
            total = await self._redis.zcard(msg_key)
            if total == 0:
                meta = await self.get_meta(conv_id)
                if meta is None:
                    return None  # Not cached at all

                # Meta exists but no messages. Check if the conversation
                # actually has messages (message_count > 0). If so, this is
                # a stale cache — return None to trigger DB re-warm.
                msg_count = int(meta.get("message_count", 0) or 0)
                if msg_count > 0:
                    return None  # Stale — messages missing, trigger re-warm

                # Genuinely empty conversation (e.g., just created)
                return {
                    "conversation_id": conv_id,
                    "messages": [],
                    "has_more": False,
                    "oldest_timestamp": None,
                }

            max_score = f"({before_score}" if before_score is not None else "+inf"

            # Fetch limit+1 to detect has_more; ZREVRANGEBYSCORE = newest first
            raw_items = await self._redis.zrevrangebyscore(
                msg_key,
                max_score,
                "-inf",
                start=0,
                num=limit + 1,
                withscores=True,
            )

            has_more = len(raw_items) > limit
            if has_more:
                raw_items = raw_items[:limit]

            result: List[Dict[str, Any]] = []
            for member, score in raw_items:
                decoded = member.decode() if isinstance(member, bytes) else member
                msg = json.loads(decoded)
                msg["_score"] = int(score)  # expose for cursor-based pagination
                result.append(msg)

            # Reverse to chronological order (oldest → newest)
            result.reverse()

            oldest_ts = result[0].get("created_at") if result else None

            return {
                "conversation_id": conv_id,
                "messages": result,
                "has_more": has_more,
                "oldest_timestamp": oldest_ts,
            }

        except Exception as exc:
            logger.warning("ConversationCache.get_messages(%d): %s", conv_id, exc)
            return None

    async def warm_from_db(
        self,
        conv_id: int,
        meta_fields: Dict[str, Any],
        messages: List[Dict[str, Any]],
    ) -> bool:
        """
        Populate Redis from DB records (lazy-load on first access).

        ``messages`` should be the list from get_messages_paginated output.
        Uses msg["id"] (DB PK) as the Sorted-Set score, preserving insertion
        order.  seq_counter is set to SESS_SCORE_OFFSET so messages added
        during this session get scores well above all historical DB scores
        with no possibility of collision.

        Uses HSETNX for seq_counter so an already-running session is not
        disrupted if warm_from_db is accidentally called twice.
        """
        try:
            max_id = max((int(m.get("id") or 0) for m in messages), default=0)
            str_meta = {k: str(v) for k, v in meta_fields.items() if v is not None}

            pipe = self._redis.pipeline()
            # Set all meta fields
            pipe.hset(self._meta_key(conv_id), mapping=str_meta)
            # Only set seq_counter if it doesn't exist yet (hsetnx = SET if Not eXists)
            pipe.hsetnx(self._meta_key(conv_id), "seq_counter", str(SESS_SCORE_OFFSET))
            pipe.expire(self._meta_key(conv_id), self._ttl)

            if messages:
                members: Dict[str, int] = {}
                for msg in messages:
                    score = int(msg.get("id") or 0)
                    members[json.dumps(msg, default=str)] = score
                pipe.zadd(self._msg_key(conv_id), members)
                pipe.expire(self._msg_key(conv_id), self._ttl)

            await pipe.execute()
            logger.info(
                "ConversationCache.warm_from_db(%d): %d messages, max_db_id=%d",
                conv_id, len(messages), max_id,
            )
            return True
        except Exception as exc:
            logger.warning("ConversationCache.warm_from_db(%d): %s", conv_id, exc)
            return False

    async def delete_messages(self, conv_id: int) -> bool:
        """
        Delete just the messages Sorted Set (preserves meta).

        Called by _bg_persist_turn after a successful DB commit so that the
        next access re-warms from DB and all messages get their real DB IDs.
        """
        try:
            await self._redis.delete(self._msg_key(conv_id))
            return True
        except Exception as exc:
            logger.warning("ConversationCache.delete_messages(%d): %s", conv_id, exc)
            return False

    async def delete(self, conv_id: int) -> bool:
        """Delete ALL Redis keys for this conversation (meta + messages)."""
        try:
            await self._redis.delete(self._meta_key(conv_id), self._msg_key(conv_id))
            return True
        except Exception as exc:
            logger.warning("ConversationCache.delete(%d): %s", conv_id, exc)
            return False
