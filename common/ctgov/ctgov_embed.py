"""
CTGov Embed - Embed clinical trial data from ClinicalTrials.gov into CtgovContent

Each trial is split into up to 5 natural-language prose chunks (design_rationale,
endpoints, eligibility, results_and_safety, context). Each chunk is embedded
independently and stored as a row in ctgov_content_embeddings.

Incremental refresh: per-chunk content_hash detects which chunks changed since last
run — only changed or missing chunks trigger a Bedrock call.

ctgov_embed (single trial): does NOT commit — caller is responsible.
bulk_ctgov_embed:           commits db_t after each batch internally.
"""

import logging
import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from common.ctgov.util_ctgov_reader import CTGovDataReader
from common.ctgov.ctgov_render import render_all_chunks
from common.llm.util_cohere_embed import CohereEmbedder
from common.sqlalchemy_models.ctgov.ctgov_content import CtgovContent, CtgovContentEmbedding

logger = logging.getLogger(__name__)


def create_content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _extract_filter_metadata(trial_data: Dict[str, Any]) -> Dict[str, Any]:
    """Extract CtgovContent filter columns from the assembled trial_data dict."""
    design = (trial_data.get('study_design') or [{}])[0]
    intervention_types = list({
        i.get('intervention_type')
        for i in trial_data.get('interventions', [])
        if i.get('intervention_type')
    })
    return {
        'overall_status':     trial_data.get('overall_status'),
        'study_type':         trial_data.get('study_type'),
        'phase_normalized':   trial_data.get('phase_normalized'),
        'has_results':        trial_data.get('has_results', False),
        'primary_purpose':    design.get('primary_purpose'),
        'mesh_conditions':    trial_data.get('mesh_conditions') or [],
        'intervention_types': intervention_types,
        'sponsor_name':       trial_data.get('lead_sponsor'),
        'sponsor_class':      trial_data.get('sponsor_class'),
        'countries':          trial_data.get('countries') or [],
        'is_pivotal':         trial_data.get('is_pivotal', False),
        'completion_year':    trial_data.get('completion_year'),
    }


def _legacy_additional_metadata(trial_data: Dict[str, Any]) -> Dict[str, Any]:
    """Build the JSONB additional_metadata field kept for backward compat."""
    return {
        'phase':         trial_data.get('phase'),
        'study_type':    trial_data.get('study_type'),
        'overall_status': trial_data.get('overall_status'),
        'conditions':    trial_data.get('conditions', []),
        'interventions': [
            i.get('intervention_name')
            for i in trial_data.get('interventions', [])
        ],
    }


# ── Result dataclasses ────────────────────────────────────────────────────────

@dataclass
class ChunkEmbedResult:
    chunk_type: str
    text_content: str
    content_hash: str
    embedding: list
    token_length: int
    was_cached: bool


@dataclass
class CtgovEmbedResult:
    """
    Result returned by ctgov_embed for a single NCT ID.

    chunk_results:    One ChunkEmbedResult per chunk type that was embedded/cached.
    needs_update:     True when any write occurred to db_t.
    embedding_source: "generated" — all chunks freshly embedded.
                      "partial"   — some chunks cached, some re-embedded.
                      "skipped"   — all chunks were already current.
    """
    nct_id: str
    ctgov_content_id: int
    chunk_results: Dict[str, ChunkEmbedResult]
    trial_data: Dict[str, Any]
    needs_update: bool
    embedding_source: str


@dataclass
class CtgovBulkEmbedSummary:
    results:   List[CtgovEmbedResult]       = field(default_factory=list)
    not_found: List[str]                    = field(default_factory=list)
    failed:    List[Dict[str, str]]         = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results) + len(self.not_found) + len(self.failed)

    @property
    def embedded(self) -> int:
        return sum(1 for r in self.results if r.needs_update)

    @property
    def cached(self) -> int:
        return sum(1 for r in self.results if not r.needs_update)


# ── Single-trial embed ────────────────────────────────────────────────────────

async def ctgov_embed(
    nct_id: str,
    db_m: AsyncSession,
    db_t: AsyncSession,
    embedder: CohereEmbedder,
    user_id: Optional[int] = None,
) -> Optional[CtgovEmbedResult]:
    """
    Ensure a single CTGov trial has up-to-date chunk embeddings.

    Incremental refresh rules per chunk:
      1. Chunk row exists with matching content_hash
         → cached; no Bedrock call for that chunk.
      2. Chunk row missing or content_hash differs
         → call Bedrock, upsert the chunk row.
      3. Existing chunk row no longer renders
         → delete the stale chunk row.
      4. CtgovContent hash differs
         → upsert CtgovContent metadata/content, but still only re-embed changed chunks.

    Does NOT commit — caller is responsible for committing db_t.
    Returns None if the trial is not found in db_m.
    """
    ctgov_reader = CTGovDataReader(db_m)
    trial_data = await ctgov_reader.read_trial_data(nct_id)
    if not trial_data:
        logger.warning(f"{nct_id}: trial not found in db_m")
        return None

    # Render chunks and hash the full text (change-detection key for CtgovContent)
    chunks: Dict[str, str] = render_all_chunks(trial_data)
    if not chunks:
        logger.warning(f"{nct_id}: no chunks rendered — skipping")
        return None

    chunk_hashes = {ct: create_content_hash(prose) for ct, prose in chunks.items()}
    source_content_hash = create_content_hash("".join(sorted(chunk_hashes.values())))
    canonical_content = "\n\n".join(f"[{ct}]\n{chunks[ct]}" for ct in sorted(chunks))

    # Fetch existing CtgovContent row
    existing_row: Optional[CtgovContent] = (await db_t.execute(
        select(CtgovContent).where(CtgovContent.nct_id == nct_id)
    )).scalar_one_or_none()

    ctgov_content_id: Optional[int] = existing_row.id if existing_row else None
    content_changed = existing_row is None or existing_row.source_content_hash != source_content_hash

    # Fetch existing embedding rows keyed by chunk_type
    existing_embs_by_chunk: Dict[str, CtgovContentEmbedding] = {}
    if ctgov_content_id:
        emb_rows = (await db_t.execute(
            select(CtgovContentEmbedding)
            .where(CtgovContentEmbedding.ctgov_content_id == ctgov_content_id)
        )).scalars().all()
        existing_embs_by_chunk = {e.chunk_type: e for e in emb_rows}

    # Classify at chunk granularity: changed/new chunks need Bedrock, unchanged
    # chunks stay cached even when the parent CtgovContent row needs an update.
    chunks_to_embed: Dict[str, str] = {}  # chunk_type → prose
    for ct, prose in chunks.items():
        existing_emb = existing_embs_by_chunk.get(ct)
        if existing_emb and existing_emb.content_hash == chunk_hashes[ct]:
            pass  # cached
        else:
            chunks_to_embed[ct] = prose

    stale_chunk_types = set(existing_embs_by_chunk) - set(chunks)

    all_cached = not chunks_to_embed and not content_changed and not stale_chunk_types
    if all_cached:
        chunk_results = {
            ct: ChunkEmbedResult(
                chunk_type=ct,
                text_content=prose,
                content_hash=chunk_hashes[ct],
                embedding=existing_embs_by_chunk[ct].embedding,
                token_length=existing_embs_by_chunk[ct].content_token_length or 0,
                was_cached=True,
            )
            for ct, prose in chunks.items()
            if ct in existing_embs_by_chunk
        }
        logger.info(f"{nct_id}: all chunks current — skipping")
        return CtgovEmbedResult(
            nct_id=nct_id,
            ctgov_content_id=ctgov_content_id,
            chunk_results=chunk_results,
            trial_data=trial_data,
            needs_update=False,
            embedding_source="skipped",
        )

    # Call Bedrock for chunks that need embedding
    embedding_data: Dict[str, Dict] = {}
    if chunks_to_embed:
        logger.info(f"{nct_id}: embedding {len(chunks_to_embed)} chunk(s) via Bedrock")
        raw = embedder.get_text_embeddings(list(chunks_to_embed.values()))
        embedding_data = {ct: raw[prose] for ct, prose in chunks_to_embed.items() if prose in raw}
        failed = [ct for ct in chunks_to_embed if chunks_to_embed[ct] not in raw]
        if failed:
            raise RuntimeError(f"{nct_id}: Bedrock failed for chunk types: {failed}")

    # Upsert CtgovContent (only when content changed or new)
    if content_changed:
        filter_meta = _extract_filter_metadata(trial_data)
        stmt = (
            insert(CtgovContent)
            .values(
                nct_id=nct_id,
                source_content_hash=source_content_hash,
                content=canonical_content,
                title=trial_data.get('brief_title'),
                trial_title=trial_data.get('official_title'),
                additional_metadata=_legacy_additional_metadata(trial_data),
                created_by=user_id,
                updated_by=user_id,
                **filter_meta,
            )
            .on_conflict_do_update(
                index_elements=['nct_id'],
                set_={
                    'source_content_hash': source_content_hash,
                    'content': canonical_content,
                    'title': trial_data.get('brief_title'),
                    'trial_title': trial_data.get('official_title'),
                    'additional_metadata': _legacy_additional_metadata(trial_data),
                    'updated_by': user_id,
                    **filter_meta,
                },
            )
            .returning(CtgovContent.id)
        )
        result = await db_t.execute(stmt)
        ctgov_content_id = result.scalar_one()

    if stale_chunk_types and ctgov_content_id:
        await db_t.execute(
            delete(CtgovContentEmbedding).where(
                CtgovContentEmbedding.ctgov_content_id == ctgov_content_id,
                CtgovContentEmbedding.chunk_type.in_(stale_chunk_types),
            )
        )

    # Upsert each chunk embedding
    chunk_results: Dict[str, ChunkEmbedResult] = {}
    for ct, prose in chunks.items():
        chunk_hash = chunk_hashes[ct]

        if ct in embedding_data:
            emb = embedding_data[ct]
            await db_t.execute(
                insert(CtgovContentEmbedding)
                .values(
                    ctgov_content_id=ctgov_content_id,
                    chunk_type=ct,
                    text_content=prose,
                    content_hash=chunk_hash,
                    content_token_length=emb['token_length'],
                    embedding_model=embedder.model_id,
                    embedding_dim=embedder.dimensions,
                    embedding=emb['embedding'],
                    created_by=user_id,
                    updated_by=user_id,
                )
                .on_conflict_do_update(
                    constraint='uq_ctgov_content_embeddings_chunk',
                    set_={
                        'text_content':         prose,
                        'content_hash':         chunk_hash,
                        'content_token_length': emb['token_length'],
                        'embedding_model':      embedder.model_id,
                        'embedding_dim':        embedder.dimensions,
                        'embedding':            emb['embedding'],
                        'updated_by':           user_id,
                    },
                )
            )
            chunk_results[ct] = ChunkEmbedResult(
                chunk_type=ct, text_content=prose, content_hash=chunk_hash,
                embedding=emb['embedding'], token_length=emb['token_length'], was_cached=False,
            )
        else:
            existing_emb = existing_embs_by_chunk.get(ct)
            if existing_emb:
                chunk_results[ct] = ChunkEmbedResult(
                    chunk_type=ct, text_content=prose, content_hash=chunk_hash,
                    embedding=existing_emb.embedding,
                    token_length=existing_emb.content_token_length or 0,
                    was_cached=True,
                )

    any_generated = any(not r.was_cached for r in chunk_results.values())
    all_generated = all(not r.was_cached for r in chunk_results.values())
    source = "generated" if all_generated else ("partial" if any_generated else "skipped")

    if stale_chunk_types:
        logger.info(f"{nct_id}: deleted stale chunk(s): {sorted(stale_chunk_types)}")
    logger.info(f"{nct_id}: {source} — {len(chunk_results)} chunk(s)")
    return CtgovEmbedResult(
        nct_id=nct_id,
        ctgov_content_id=ctgov_content_id,
        chunk_results=chunk_results,
        trial_data=trial_data,
        needs_update=True,
        embedding_source=source,
    )


# ── Bulk embed ────────────────────────────────────────────────────────────────

async def bulk_ctgov_embed(
    nct_ids: List[str],
    db_m: AsyncSession,
    db_t: AsyncSession,
    embedder: CohereEmbedder,
    user_id: Optional[int] = None,
    batch_size: int = 100,
) -> CtgovBulkEmbedSummary:
    """
    Ensure a large set of CTGov trials have up-to-date chunk embeddings.

    Per-batch query count (O(1) w.r.t. batch size):
      Phase 1 (trial reads):    14+ bulk IN queries against db_m (added BrowseConditions + Facilities)
      Phase 2 (content check):   1 bulk IN query against db_t
      Phase 3 (embedding check): 1 bulk IN query against db_t
      Phase 6 (Bedrock):         1 call, parallel batches via ThreadPoolExecutor
      Phase 7 (content upsert):  1 multi-row INSERT ON CONFLICT RETURNING
      Phase 8 (emb upsert):      1 multi-row INSERT ON CONFLICT DO UPDATE
      Commit:                    1 commit per batch

    Commits db_t after each successful batch. A batch failure rolls back that batch
    but does not affect prior committed batches.
    """
    summary = CtgovBulkEmbedSummary()
    if not nct_ids:
        return summary

    seen: set = set()
    unique_ids = [n for n in nct_ids if not (n in seen or seen.add(n))]
    ctgov_reader = CTGovDataReader(db_m)

    batches = [unique_ids[i:i + batch_size] for i in range(0, len(unique_ids), batch_size)]
    logger.info(f"bulk_ctgov_embed: {len(unique_ids)} trials → {len(batches)} batch(es)")

    for batch_num, batch_ids in enumerate(batches, start=1):
        logger.info(f"bulk_ctgov_embed: batch {batch_num}/{len(batches)} ({len(batch_ids)} trials)")
        try:
            await _process_batch(batch_ids, ctgov_reader, db_t, embedder, user_id, summary)
            await db_t.commit()
            logger.info(f"bulk_ctgov_embed: batch {batch_num} committed")
        except Exception as e:
            logger.error(f"bulk_ctgov_embed: batch {batch_num} failed — rolling back. Error: {e}", exc_info=True)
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
    embedder: CohereEmbedder,
    user_id: Optional[int],
    summary: CtgovBulkEmbedSummary,
) -> None:
    """
    Process one batch. Does NOT commit — bulk_ctgov_embed commits after each call.
    Raises on unexpected errors so the caller can roll back.
    """
    # ── Phase 1: Bulk-read trial data ─────────────────────────────────────────
    bulk_trial_data = await ctgov_reader.read_bulk_trial_data(batch_ids)

    batch_not_found = [n for n in batch_ids if n not in bulk_trial_data]
    summary.not_found.extend(batch_not_found)
    if batch_not_found:
        logger.warning(f"  {len(batch_not_found)} NCT IDs not found in db_m")

    # Render chunks and compute hashes for every trial in the batch
    # trial_items: (nct_id, trial_data, full_text, full_text_hash, chunks, chunk_hashes)
    trial_items: List[Tuple] = []
    for nct_id, td in bulk_trial_data.items():
        chunks = render_all_chunks(td)
        if not chunks:
            logger.warning(f"  {nct_id}: no chunks rendered — skipping")
            continue
        chunk_hashes = {ct: create_content_hash(prose) for ct, prose in chunks.items()}
        source_content_hash = create_content_hash("".join(sorted(chunk_hashes.values())))
        canonical_content = "\n\n".join(f"[{ct}]\n{chunks[ct]}" for ct in sorted(chunks))
        trial_items.append((nct_id, td, canonical_content, source_content_hash, chunks, chunk_hashes))

    if not trial_items:
        return

    # ── Phase 2: Bulk-fetch existing CtgovContent rows — 1 query ─────────────
    nct_ids_in_batch = [item[0] for item in trial_items]
    existing_content_rows = (await db_t.execute(
        select(CtgovContent).where(CtgovContent.nct_id.in_(nct_ids_in_batch))
    )).scalars().all()
    existing_by_nct: Dict[str, CtgovContent] = {row.nct_id: row for row in existing_content_rows}

    # ── Phase 3: Bulk-fetch existing embedding rows — 1 query ─────────────────
    known_content_ids = [row.id for row in existing_content_rows]
    # Key: (ctgov_content_id, chunk_type)
    existing_embs: Dict[Tuple[int, str], CtgovContentEmbedding] = {}
    existing_chunk_types_by_content_id: Dict[int, set] = defaultdict(set)
    if known_content_ids:
        emb_rows = (await db_t.execute(
            select(CtgovContentEmbedding)
            .where(CtgovContentEmbedding.ctgov_content_id.in_(known_content_ids))
        )).scalars().all()
        existing_embs = {(e.ctgov_content_id, e.chunk_type): e for e in emb_rows}
        for e in emb_rows:
            existing_chunk_types_by_content_id[e.ctgov_content_id].add(e.chunk_type)

    # ── Phase 4: Classify each (trial, chunk) pair ────────────────────────────
    # content_id_by_nct: maps nct_id → existing content id (None for new trials)
    content_id_by_nct: Dict[str, Optional[int]] = {
        item[0]: existing_by_nct[item[0]].id if item[0] in existing_by_nct else None
        for item in trial_items
    }

    # Which trials need their CtgovContent row updated?
    needs_content_upsert: List[Tuple] = []
    # (nct_id, td, full_text, full_text_hash, chunks, chunk_hashes)

    # Which (trial, chunk) pairs need a Bedrock call?
    # {nct_id: {chunk_type: prose}}
    chunks_to_embed_by_nct: Dict[str, Dict[str, str]] = defaultdict(dict)
    # Which (trial, chunk) pairs are fully cached?
    # {nct_id: {chunk_type: existing_emb}}
    cached_chunks_by_nct: Dict[str, Dict[str, CtgovContentEmbedding]] = defaultdict(dict)
    # Which previously stored chunks no longer render and must be deleted?
    stale_chunks_by_nct: Dict[str, set] = defaultdict(set)

    for nct_id, td, canonical_content, source_content_hash, chunks, chunk_hashes in trial_items:
        existing_row = existing_by_nct.get(nct_id)
        existing_content_id = content_id_by_nct[nct_id]
        content_changed = existing_row is None or existing_row.source_content_hash != source_content_hash

        if content_changed:
            needs_content_upsert.append((nct_id, td, canonical_content, source_content_hash, chunks, chunk_hashes))

        for ct, prose in chunks.items():
            existing_emb = existing_embs.get((existing_content_id, ct)) if existing_content_id else None
            if existing_emb and existing_emb.content_hash == chunk_hashes[ct]:
                cached_chunks_by_nct[nct_id][ct] = existing_emb
            else:
                chunks_to_embed_by_nct[nct_id][ct] = prose

        if existing_content_id:
            stale = existing_chunk_types_by_content_id[existing_content_id] - set(chunks)
            if stale:
                stale_chunks_by_nct[nct_id].update(stale)

    # Collect fully-cached trials (no writes at all)
    content_upsert_nct_ids = {item[0] for item in needs_content_upsert}
    fully_cached_nct_ids = {
        nct_id for nct_id, _, _, _, chunks, _ in trial_items
        if nct_id not in chunks_to_embed_by_nct
        and nct_id not in content_upsert_nct_ids
        and nct_id not in stale_chunks_by_nct
        and len(cached_chunks_by_nct.get(nct_id, {})) == len(chunks)
    }
    for nct_id, td, _, _, chunks, chunk_hashes in trial_items:
        if nct_id not in fully_cached_nct_ids:
            continue
        existing_content_id = content_id_by_nct[nct_id]
        chunk_results = {
            ct: ChunkEmbedResult(
                chunk_type=ct, text_content=prose, content_hash=chunk_hashes[ct],
                embedding=cached_chunks_by_nct[nct_id][ct].embedding,
                token_length=cached_chunks_by_nct[nct_id][ct].content_token_length or 0,
                was_cached=True,
            )
            for ct, prose in chunks.items()
        }
        summary.results.append(CtgovEmbedResult(
            nct_id=nct_id, ctgov_content_id=existing_content_id,
            chunk_results=chunk_results, trial_data=td,
            needs_update=False, embedding_source="skipped",
        ))

    nct_ids_needing_work = (
        set(chunks_to_embed_by_nct.keys())
        | content_upsert_nct_ids
        | set(stale_chunks_by_nct.keys())
    )
    if not nct_ids_needing_work:
        logger.info(f"  {len(fully_cached_nct_ids)} fully cached, 0 need Bedrock")
        return

    logger.info(
        f"  {len(fully_cached_nct_ids)} fully cached, "
        f"{len(chunks_to_embed_by_nct)} need Bedrock, "
        f"{len(stale_chunks_by_nct)} have stale chunks"
    )

    # ── Phase 6: Bedrock call — all unique texts across all trials ────────────
    # Collect unique prose strings (same prose from different trials shares one call)
    all_unique_texts = list({
        prose
        for chunks_map in chunks_to_embed_by_nct.values()
        for prose in chunks_map.values()
    })
    embedding_batch: Dict[str, Dict] = {}
    if all_unique_texts:
        embedding_batch = embedder.get_text_embeddings(all_unique_texts)

    failed_texts = {t for t in all_unique_texts if t not in embedding_batch}
    if failed_texts:
        logger.error(f"  Bedrock failed for {len(failed_texts)} text(s)")

    # ── Phase 7: Bulk upsert CtgovContent for trials with changed content ─────
    if needs_content_upsert:
        upsert_rows = []
        for nct_id, td, canonical_content, source_content_hash, _, _ in needs_content_upsert:
            row = {
                'nct_id': nct_id,
                'source_content_hash': source_content_hash,
                'content': canonical_content,
                'title': td.get('brief_title'),
                'trial_title': td.get('official_title'),
                'additional_metadata': _legacy_additional_metadata(td),
                'created_by': user_id,
                'updated_by': user_id,
                **_extract_filter_metadata(td),
            }
            upsert_rows.append(row)

        content_stmt = insert(CtgovContent).values(upsert_rows)
        update_cols = {
            'source_content_hash': content_stmt.excluded.source_content_hash,
            'content':             content_stmt.excluded.content,
            'title':               content_stmt.excluded.title,
            'trial_title':         content_stmt.excluded.trial_title,
            'additional_metadata': content_stmt.excluded.additional_metadata,
            'updated_by':          content_stmt.excluded.updated_by,
            'overall_status':      content_stmt.excluded.overall_status,
            'study_type':          content_stmt.excluded.study_type,
            'phase_normalized':    content_stmt.excluded.phase_normalized,
            'has_results':         content_stmt.excluded.has_results,
            'primary_purpose':     content_stmt.excluded.primary_purpose,
            'mesh_conditions':     content_stmt.excluded.mesh_conditions,
            'intervention_types':  content_stmt.excluded.intervention_types,
            'sponsor_name':        content_stmt.excluded.sponsor_name,
            'sponsor_class':       content_stmt.excluded.sponsor_class,
            'countries':           content_stmt.excluded.countries,
            'is_pivotal':          content_stmt.excluded.is_pivotal,
            'completion_year':     content_stmt.excluded.completion_year,
        }
        content_stmt = content_stmt.on_conflict_do_update(
            index_elements=['nct_id'],
            set_=update_cols,
        ).returning(CtgovContent.nct_id, CtgovContent.id)
        returned_rows = (await db_t.execute(content_stmt)).all()
        for row in returned_rows:
            content_id_by_nct[row.nct_id] = row.id

    for nct_id, stale_chunk_types in stale_chunks_by_nct.items():
        content_id = content_id_by_nct.get(nct_id)
        if content_id is None:
            logger.error(f"  {nct_id}: content_id missing for stale chunk cleanup")
            summary.failed.append({"nct_id": nct_id, "error": "content_id missing for stale cleanup"})
            continue
        await db_t.execute(
            delete(CtgovContentEmbedding).where(
                CtgovContentEmbedding.ctgov_content_id == content_id,
                CtgovContentEmbedding.chunk_type.in_(stale_chunk_types),
            )
        )

    # ── Phase 8: Bulk upsert embeddings — ON CONFLICT per (content_id, chunk_type) ──
    embed_upsert_rows = []
    failed_by_nct: Dict[str, List[str]] = defaultdict(list)

    for nct_id, chunks_map in chunks_to_embed_by_nct.items():
        content_id = content_id_by_nct.get(nct_id)
        if content_id is None:
            logger.error(f"  {nct_id}: content_id missing after upsert — skipping")
            summary.failed.append({"nct_id": nct_id, "error": "content_id missing"})
            continue

        # Find the chunk_hashes for this trial
        item = next((i for i in trial_items if i[0] == nct_id), None)
        if not item:
            continue
        _, _, _, _, _, chunk_hashes = item

        for ct, prose in chunks_map.items():
            if prose in failed_texts:
                failed_by_nct[nct_id].append(ct)
                continue
            emb = embedding_batch[prose]
            embed_upsert_rows.append({
                'ctgov_content_id':     content_id,
                'chunk_type':           ct,
                'text_content':         prose,
                'content_hash':         chunk_hashes[ct],
                'content_token_length': emb['token_length'],
                'embedding_model':      embedder.model_id,
                'embedding_dim':        embedder.dimensions,
                'embedding':            emb['embedding'],
                'created_by':           user_id,
                'updated_by':           user_id,
            })

    if embed_upsert_rows:
        emb_stmt = insert(CtgovContentEmbedding).values(embed_upsert_rows)
        emb_stmt = emb_stmt.on_conflict_do_update(
            constraint='uq_ctgov_content_embeddings_chunk',
            set_={
                'text_content':         emb_stmt.excluded.text_content,
                'content_hash':         emb_stmt.excluded.content_hash,
                'content_token_length': emb_stmt.excluded.content_token_length,
                'embedding_model':      emb_stmt.excluded.embedding_model,
                'embedding_dim':        emb_stmt.excluded.embedding_dim,
                'embedding':            emb_stmt.excluded.embedding,
                'updated_by':           emb_stmt.excluded.updated_by,
            },
        )
        await db_t.execute(emb_stmt)

    # ── Phase 9: Accumulate results ───────────────────────────────────────────
    for nct_id in nct_ids_needing_work:
        item = next((i for i in trial_items if i[0] == nct_id), None)
        if not item:
            continue
        _, td, _, _, chunks, chunk_hashes = item
        content_id = content_id_by_nct.get(nct_id)
        existing_content_id = existing_by_nct[nct_id].id if nct_id in existing_by_nct else None

        if nct_id in failed_by_nct and len(failed_by_nct[nct_id]) == len(chunks):
            summary.failed.append({"nct_id": nct_id, "error": "all chunks failed Bedrock"})
            continue

        chunk_results: Dict[str, ChunkEmbedResult] = {}
        for ct, prose in chunks.items():
            chunk_hash = chunk_hashes[ct]
            if ct in chunks_to_embed_by_nct.get(nct_id, {}):
                emb = embedding_batch.get(prose)
                if emb:
                    chunk_results[ct] = ChunkEmbedResult(
                        chunk_type=ct, text_content=prose, content_hash=chunk_hash,
                        embedding=emb['embedding'], token_length=emb['token_length'],
                        was_cached=False,
                    )
            else:
                existing_emb = existing_embs.get((existing_content_id, ct))
                if existing_emb:
                    chunk_results[ct] = ChunkEmbedResult(
                        chunk_type=ct, text_content=prose, content_hash=chunk_hash,
                        embedding=existing_emb.embedding,
                        token_length=existing_emb.content_token_length or 0,
                        was_cached=True,
                    )

        if not chunk_results:
            summary.failed.append({"nct_id": nct_id, "error": "no chunk results assembled"})
            continue

        all_gen = all(not r.was_cached for r in chunk_results.values())
        any_gen = any(not r.was_cached for r in chunk_results.values())
        source = "generated" if all_gen else ("partial" if any_gen else "skipped")

        summary.results.append(CtgovEmbedResult(
            nct_id=nct_id, ctgov_content_id=content_id,
            chunk_results=chunk_results, trial_data=td,
            needs_update=True, embedding_source=source,
        ))
