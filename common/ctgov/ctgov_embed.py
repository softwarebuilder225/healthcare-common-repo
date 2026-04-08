"""
CTGov Embed - Embed clinical trial data from ClinicalTrials.gov into CtgovContent

This utility:
1. Reads trial data from the ctgov schema (db_m)
2. Formats it into structured text and computes a content hash
3. Deduplicates against CtgovContent using the hash
4. Generates embeddings via Bedrock when content is new or changed
5. Upserts CtgovContent and CtgovContentEmbedding

Returns a result dataclass that callers use to drive their own downstream upserts
(e.g. KnowledgeBase, KnowledgeBaseEmbedding) — this module has no knowledge of those.

ctgov_embed (single trial): does NOT commit — caller is responsible for committing db_t.
bulk_ctgov_embed:           commits db_t after each batch internally.
"""

import logging
import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from common.ctgov.util_ctgov_reader import CTGovDataReader
from common.llm.util_bedrock_embed import BedrockEmbedder
from common.sqlalchemy_models.ctgov.ctgov_content import CtgovContent, CtgovContentEmbedding

logger = logging.getLogger(__name__)


def create_content_hash(content: str) -> str:
    """SHA-256 hash of text content, used for deduplication."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


@dataclass
class CtgovEmbedResult:
    """
    Result returned by ctgov_embed for a single NCT ID.

    Attributes:
        nct_id:            The NCT ID that was processed.
        ctgov_content_id:  PK of the CtgovContent row (new or existing).
        embedding_vector:  The embedding vector (from Bedrock or the existing row).
        token_length:      Token count reported by the embedder.
        formatted_text:    The structured text that was embedded.
        content_hash:      SHA-256 hash of formatted_text.
        trial_data:        Raw trial data dict from CTGovDataReader.
        needs_update:      True when CtgovContent / embedding was written; False when
                           both were already current (caller may still need to write
                           its own downstream tables using the returned vector).
        embedding_source:  "generated" — Bedrock was called for a new/changed trial.
                           "skipped"   — content and CtgovContentEmbedding were already
                                         up to date; no writes occurred.
    """
    nct_id: str
    ctgov_content_id: int
    embedding_vector: list
    token_length: int
    formatted_text: str
    content_hash: str
    trial_data: Dict[str, Any]
    needs_update: bool
    embedding_source: str  # "generated" | "skipped"


async def ctgov_embed(
    nct_id: str,
    db_m: AsyncSession,
    db_t: AsyncSession,
    embedder: BedrockEmbedder,
    user_id: Optional[int] = None,
) -> Optional[CtgovEmbedResult]:
    """
    Ensure a single CTGov trial is embedded in CtgovContent / CtgovContentEmbedding.

    Deduplication rules
    -------------------
    1. CtgovContent hash matches AND CtgovContentEmbedding row exists
       → nothing to do; returns result with needs_update=False and the existing vector.
    2. Hash matches but CtgovContentEmbedding is missing (partial prior failure)
       → calls Bedrock, writes CtgovContentEmbedding; needs_update=True.
    3. Hash differs (content changed) or trial is brand-new
       → calls Bedrock, upserts CtgovContent and CtgovContentEmbedding; needs_update=True.

    Does NOT commit — the caller is responsible for committing db_t.

    Args:
        nct_id:   NCT ID of the trial (e.g. "NCT04280783").
        db_m:     AsyncSession for the manage DB (ctgov schema, read-only here).
        db_t:     AsyncSession for the portal DB (CtgovContent upserts).
        embedder: Shared BedrockEmbedder instance.
        user_id:  User performing the action (written to created_by / updated_by columns).

    Returns:
        CtgovEmbedResult, or None if the trial was not found in db_m.

    Raises:
        RuntimeError: If Bedrock fails to return an embedding.
    """
    # ── Step 1: Read and format ──────────────────────────────────────────────
    ctgov_reader = CTGovDataReader(db_m)
    trial_data = await ctgov_reader.read_trial_data(nct_id)
    if not trial_data:
        logger.warning(f"{nct_id}: Trial data not found in database")
        return None

    formatted_text = ctgov_reader.format_trial_as_text(trial_data)
    content_hash = create_content_hash(formatted_text)

    # ── Step 2: Check existing CtgovContent row ──────────────────────────────
    existing_row = (await db_t.execute(
        select(CtgovContent).where(CtgovContent.nct_id == nct_id)
    )).scalar_one_or_none()

    content_unchanged = (
        existing_row is not None and
        existing_row.source_content_hash == content_hash
    )
    ctgov_content_id: Optional[int] = existing_row.id if existing_row else None

    # ── Step 3: Deduplication short-circuit ─────────────────────────────────
    if content_unchanged and ctgov_content_id:
        existing_emb = (await db_t.execute(
            select(CtgovContentEmbedding)
            .where(CtgovContentEmbedding.ctgov_content_id == ctgov_content_id)
            .limit(1)
        )).scalar_one_or_none()

        if existing_emb:
            logger.info(f"{nct_id}: Content and embedding up to date — skipping")
            return CtgovEmbedResult(
                nct_id=nct_id,
                ctgov_content_id=ctgov_content_id,
                embedding_vector=existing_emb.embedding,
                token_length=existing_emb.content_token_length or 0,
                formatted_text=formatted_text,
                content_hash=content_hash,
                trial_data=trial_data,
                needs_update=False,
                embedding_source="skipped",
            )
        # Embedding row missing — fall through to generate it

    # ── Step 4: Generate embedding via Bedrock ───────────────────────────────
    logger.info(f"{nct_id}: Generating embedding via Bedrock...")
    embedding_result = embedder.get_text_embeddings([formatted_text])
    if formatted_text not in embedding_result:
        raise RuntimeError(f"Bedrock did not return an embedding for {nct_id}")

    embedding_data = embedding_result[formatted_text]
    embedding_vector = embedding_data["embedding"]
    token_length = embedding_data["token_length"]

    # ── Step 5: Upsert CtgovContent (only when content changed or is new) ────
    if not content_unchanged:
        ctgov_content_stmt = (
            insert(CtgovContent)
            .values(
                nct_id=nct_id,
                source_content_hash=content_hash,
                content=formatted_text,
                title=trial_data.get("brief_title"),
                trial_title=trial_data.get("official_title"),
                additional_metadata={
                    "phase": trial_data.get("phase"),
                    "study_type": trial_data.get("study_type"),
                    "overall_status": trial_data.get("overall_status"),
                    "conditions": trial_data.get("conditions", []),
                    "interventions": [
                        i.get("intervention_name")
                        for i in trial_data.get("interventions", [])
                    ],
                },
                updated_by=user_id,
                created_by=user_id,
            )
            .on_conflict_do_update(
                index_elements=["nct_id"],
                set_={
                    "source_content_hash": content_hash,
                    "content": formatted_text,
                    "title": trial_data.get("brief_title"),
                    "trial_title": trial_data.get("official_title"),
                    "additional_metadata": {
                        "phase": trial_data.get("phase"),
                        "study_type": trial_data.get("study_type"),
                        "overall_status": trial_data.get("overall_status"),
                        "conditions": trial_data.get("conditions", []),
                        "interventions": [
                            i.get("intervention_name")
                            for i in trial_data.get("interventions", [])
                        ],
                    },
                    "updated_by": user_id,
                },
            )
            .returning(CtgovContent.id)
        )
        result = await db_t.execute(ctgov_content_stmt)
        ctgov_content_id = result.scalar_one()

    # ── Step 6: Upsert CtgovContentEmbedding ────────────────────────────────
    await db_t.execute(
        delete(CtgovContentEmbedding).where(
            CtgovContentEmbedding.ctgov_content_id == ctgov_content_id
        )
    )
    await db_t.execute(
        insert(CtgovContentEmbedding).values(
            ctgov_content_id=ctgov_content_id,
            embedding_type="full_text",
            text_content=formatted_text,
            content_token_length=token_length,
            embedding=embedding_vector,
            created_by=user_id,
            updated_by=user_id,
        )
    )

    logger.info(f"{nct_id}: Embedding written successfully")
    return CtgovEmbedResult(
        nct_id=nct_id,
        ctgov_content_id=ctgov_content_id,
        embedding_vector=embedding_vector,
        token_length=token_length,
        formatted_text=formatted_text,
        content_hash=content_hash,
        trial_data=trial_data,
        needs_update=True,
        embedding_source="generated",
    )


@dataclass
class CtgovBulkEmbedSummary:
    """
    Aggregated result from bulk_ctgov_embed.

    Attributes:
        results:       CtgovEmbedResult for every successfully processed NCT ID.
        not_found:     NCT IDs whose trial data was not present in db_m.
        failed:        NCT IDs that raised an exception during processing.
        total:         Total NCT IDs submitted.
        embedded:      Count where Bedrock was called (new / changed content).
        cached:        Count where content + embedding were already up to date.
    """
    results: List[CtgovEmbedResult] = field(default_factory=list)
    not_found: List[str] = field(default_factory=list)
    failed: List[Dict[str, str]] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results) + len(self.not_found) + len(self.failed)

    @property
    def embedded(self) -> int:
        return sum(1 for r in self.results if r.needs_update)

    @property
    def cached(self) -> int:
        return sum(1 for r in self.results if not r.needs_update)


async def bulk_ctgov_embed(
    nct_ids: List[str],
    db_m: AsyncSession,
    db_t: AsyncSession,
    embedder: BedrockEmbedder,
    user_id: Optional[int] = None,
    batch_size: int = 100,
) -> CtgovBulkEmbedSummary:
    """
    Ensure a large set of CTGov trials are embedded in CtgovContent / CtgovContentEmbedding.

    Trials are split into batches of `batch_size`. Each batch runs all phases and is
    committed independently, so a failure in one batch does not roll back progress
    already made by previous batches.

    Per-batch query count is O(1) with respect to batch size:
      Phase 1 (trial reads):    12 bulk IN queries against db_m
      Phase 2 (content check):   1 bulk IN query against db_t
      Phase 3 (embedding check): 1 bulk IN query against db_t
      Phase 6 (Bedrock):         1 call, internally parallel via ThreadPoolExecutor
      Phase 7 (content upsert):  1 multi-row INSERT ON CONFLICT RETURNING
      Phase 8 (emb delete):      1 bulk DELETE IN
      Phase 9 (emb insert):      1 multi-row INSERT
      Commit:                    1 commit per batch
    Total per batch: ~17 queries + 1 commit  (vs. ~15×batch_size queries before)

    Deduplication rules
    -------------------
    1. Hash matches + CtgovContentEmbedding exists  → cached, no writes.
    2. Hash matches but CtgovContentEmbedding missing → Bedrock + write embedding only.
    3. Hash differs / brand-new trial               → Bedrock + upsert content + embedding.

    Args:
        nct_ids:    List of NCT IDs to process (duplicates are deduplicated automatically).
        db_m:       AsyncSession for the manage DB (ctgov schema, read-only here).
        db_t:       AsyncSession for the portal DB (CtgovContent upserts).
        embedder:   Shared BedrockEmbedder instance.
        user_id:    User performing the action.
        batch_size: Number of trials per commit batch (default 100).

    Returns:
        CtgovBulkEmbedSummary accumulating results across all batches.
    """
    summary = CtgovBulkEmbedSummary()

    if not nct_ids:
        return summary

    # Deduplicate while preserving order
    seen: set = set()
    unique_nct_ids = [n for n in nct_ids if not (n in seen or seen.add(n))]

    ctgov_reader = CTGovDataReader(db_m)

    # Split into batches
    batches = [unique_nct_ids[i:i + batch_size] for i in range(0, len(unique_nct_ids), batch_size)]
    logger.info(
        f"bulk_ctgov_embed: {len(unique_nct_ids)} trials → "
        f"{len(batches)} batch(es) of up to {batch_size}"
    )

    for batch_num, batch_ids in enumerate(batches, start=1):
        logger.info(f"bulk_ctgov_embed: batch {batch_num}/{len(batches)} ({len(batch_ids)} trials)")
        try:
            await _process_batch(
                batch_ids=batch_ids,
                ctgov_reader=ctgov_reader,
                db_t=db_t,
                embedder=embedder,
                user_id=user_id,
                summary=summary,
            )
            await db_t.commit()
            logger.info(f"bulk_ctgov_embed: batch {batch_num} committed")
        except Exception as e:
            logger.error(
                f"bulk_ctgov_embed: batch {batch_num} failed — rolling back. Error: {e}",
                exc_info=True,
            )
            await db_t.rollback()
            for nct_id in batch_ids:
                summary.failed.append({"nct_id": nct_id, "error": f"batch error: {e}"})

    logger.info(
        f"bulk_ctgov_embed complete: {summary.embedded} embedded, "
        f"{summary.cached} cached, {len(summary.not_found)} not found, "
        f"{len(summary.failed)} failed"
    )
    return summary


async def _process_batch(
    batch_ids: List[str],
    ctgov_reader: CTGovDataReader,
    db_t: AsyncSession,
    embedder: BedrockEmbedder,
    user_id: Optional[int],
    summary: "CtgovBulkEmbedSummary",
) -> None:
    """
    Run all phases for one batch and append results into summary.
    Does NOT commit — bulk_ctgov_embed commits after each successful call.
    Raises on any unexpected error so the caller can roll back.
    """
    # ── Phase 1: Bulk-read trial data — 12 queries for the whole batch ───────
    bulk_trial_data = await ctgov_reader.read_bulk_trial_data(batch_ids)

    batch_not_found = [n for n in batch_ids if n not in bulk_trial_data]
    summary.not_found.extend(batch_not_found)
    if batch_not_found:
        logger.warning(f"  {len(batch_not_found)} NCT IDs not found in db_m")

    trial_items: List[tuple] = []
    for nct_id, td in bulk_trial_data.items():
        fmt = ctgov_reader.format_trial_as_text(td)
        trial_items.append((nct_id, td, fmt, create_content_hash(fmt)))

    if not trial_items:
        return

    # ── Phase 2: Bulk-fetch existing CtgovContent rows — 1 query ─────────────
    nct_ids_in_batch = [item[0] for item in trial_items]
    existing_content_rows = (await db_t.execute(
        select(CtgovContent).where(CtgovContent.nct_id.in_(nct_ids_in_batch))
    )).scalars().all()
    existing_by_nct: Dict[str, CtgovContent] = {row.nct_id: row for row in existing_content_rows}

    # ── Phase 3: Bulk-fetch existing CtgovContentEmbedding rows — 1 query ────
    known_content_ids = [row.id for row in existing_content_rows]
    existing_embs_by_content_id: Dict[int, CtgovContentEmbedding] = {}
    if known_content_ids:
        emb_rows = (await db_t.execute(
            select(CtgovContentEmbedding)
            .where(CtgovContentEmbedding.ctgov_content_id.in_(known_content_ids))
        )).scalars().all()
        existing_embs_by_content_id = {e.ctgov_content_id: e for e in emb_rows}

    # ── Phase 4: Classify ─────────────────────────────────────────────────────
    fully_cached: List[tuple] = []
    needs_bedrock: List[tuple] = []

    for nct_id, trial_data, fmt, h in trial_items:
        existing_row = existing_by_nct.get(nct_id)
        content_unchanged = existing_row is not None and existing_row.source_content_hash == h

        if content_unchanged:
            existing_emb = existing_embs_by_content_id.get(existing_row.id)
            if existing_emb:
                fully_cached.append((nct_id, trial_data, fmt, h, existing_row, existing_emb))
                continue
            needs_bedrock.append((nct_id, trial_data, fmt, h, True, existing_row.id))
        else:
            needs_bedrock.append((nct_id, trial_data, fmt, h, False, None))

    logger.info(
        f"  {len(fully_cached)} cached, {len(needs_bedrock)} need Bedrock"
    )

    # ── Phase 5: Collect cached results (no writes) ───────────────────────────
    for nct_id, trial_data, fmt, h, existing_row, existing_emb in fully_cached:
        summary.results.append(CtgovEmbedResult(
            nct_id=nct_id,
            ctgov_content_id=existing_row.id,
            embedding_vector=existing_emb.embedding,
            token_length=existing_emb.content_token_length or 0,
            formatted_text=fmt,
            content_hash=h,
            trial_data=trial_data,
            needs_update=False,
            embedding_source="skipped",
        ))

    if not needs_bedrock:
        return

    # ── Phase 6: Bedrock call — parallel via ThreadPoolExecutor ──────────────
    texts_to_embed = [fmt for _, _, fmt, _, _, _ in needs_bedrock]
    embedding_batch = embedder.get_text_embeddings(texts_to_embed)

    failed_nct_ids = {
        nct_id for nct_id, _, fmt, _, _, _ in needs_bedrock if fmt not in embedding_batch
    }
    for nct_id in failed_nct_ids:
        logger.error(f"  {nct_id}: Bedrock did not return an embedding")
        summary.failed.append({"nct_id": nct_id, "error": "Bedrock embedding missing"})

    processable = [
        (nct_id, td, fmt, h, unchanged, cid)
        for nct_id, td, fmt, h, unchanged, cid in needs_bedrock
        if nct_id not in failed_nct_ids
    ]

    if not processable:
        return

    # ── Phase 7: Bulk upsert CtgovContent — 1 query ───────────────────────────
    content_to_upsert = [
        (nct_id, td, fmt, h)
        for nct_id, td, fmt, h, unchanged, _ in processable
        if not unchanged
    ]

    id_by_nct: Dict[str, int] = {}
    if content_to_upsert:
        upsert_rows = [
            {
                "nct_id": nct_id,
                "source_content_hash": h,
                "content": fmt,
                "title": td.get("brief_title"),
                "trial_title": td.get("official_title"),
                "additional_metadata": {
                    "phase": td.get("phase"),
                    "study_type": td.get("study_type"),
                    "overall_status": td.get("overall_status"),
                    "conditions": td.get("conditions", []),
                    "interventions": [i.get("intervention_name") for i in td.get("interventions", [])],
                },
                "updated_by": user_id,
                "created_by": user_id,
            }
            for nct_id, td, fmt, h in content_to_upsert
        ]
        content_stmt = insert(CtgovContent).values(upsert_rows)
        content_stmt = content_stmt.on_conflict_do_update(
            index_elements=["nct_id"],
            set_={
                "source_content_hash": content_stmt.excluded.source_content_hash,
                "content": content_stmt.excluded.content,
                "title": content_stmt.excluded.title,
                "trial_title": content_stmt.excluded.trial_title,
                "additional_metadata": content_stmt.excluded.additional_metadata,
                "updated_by": content_stmt.excluded.updated_by,
            },
        ).returning(CtgovContent.nct_id, CtgovContent.id)
        rows = (await db_t.execute(content_stmt)).all()
        id_by_nct = {row.nct_id: row.id for row in rows}

    # Full nct_id → content_id map for this batch
    content_id_by_nct: Dict[str, int] = {
        **id_by_nct,
        **{nct_id: cid for nct_id, _, _, _, unchanged, cid in processable if unchanged},
    }

    # ── Phase 8: Bulk delete stale embeddings — 1 query ──────────────────────
    await db_t.execute(
        delete(CtgovContentEmbedding).where(
            CtgovContentEmbedding.ctgov_content_id.in_(list(content_id_by_nct.values()))
        )
    )

    # ── Phase 9: Bulk insert new embeddings — 1 query ────────────────────────
    fmt_by_nct = {nct_id: fmt for nct_id, _, fmt, _, _, _ in processable}
    embed_rows = [
        {
            "ctgov_content_id": content_id_by_nct[nct_id],
            "embedding_type": "full_text",
            "text_content": fmt_by_nct[nct_id],
            "content_token_length": embedding_batch[fmt_by_nct[nct_id]]["token_length"],
            "embedding": embedding_batch[fmt_by_nct[nct_id]]["embedding"],
            "created_by": user_id,
            "updated_by": user_id,
        }
        for nct_id in content_id_by_nct
    ]
    await db_t.execute(insert(CtgovContentEmbedding).values(embed_rows))

    # ── Phase 10: Accumulate results ─────────────────────────────────────────
    for nct_id, trial_data, fmt, h, _, _ in processable:
        emb_data = embedding_batch[fmt]
        summary.results.append(CtgovEmbedResult(
            nct_id=nct_id,
            ctgov_content_id=content_id_by_nct[nct_id],
            embedding_vector=emb_data["embedding"],
            token_length=emb_data["token_length"],
            formatted_text=fmt,
            content_hash=h,
            trial_data=trial_data,
            needs_update=True,
            embedding_source="generated",
        ))
