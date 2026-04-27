"""
CTGov Retrieve - Two-stage RAG retrieval over the ClinicalTrials.gov corpus

Stage 1 (vector search): Embed the query with Cohere search_query input type and run
cosine-distance ANN via the HNSW index on ctgov_content_embeddings.embedding, filtered
by optional metadata predicates on ctgov_content. Returns top_k_vector candidates.

Stage 2 (rerank): Pass the candidate texts to Cohere Rerank v3.5 on Bedrock to score
semantic relevance against the query. Returns top_k_rerank RetrievedChunk objects
sorted by relevance_score descending.

The two-stage design keeps latency low: ANN over a prefiltered set is cheap, and the
reranker sees at most top_k_vector short texts — not the full corpus.
"""

import boto3
import json
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

from botocore.exceptions import ClientError
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from common.llm.util_cohere_embed import CohereEmbedder
from common.sqlalchemy_models.ctgov.ctgov_content import CtgovContent, CtgovContentEmbedding

logger = logging.getLogger(__name__)


class CohereRerankerConfig:
    MODEL_ID = "cohere.rerank-v3-5"
    MAX_WORKERS = 1  # rerank is one call, not parallelized


class CohereReranker:
    def __init__(self, model_id: str = None, region_name: str = 'us-east-1'):
        self.model_id = model_id or CohereRerankerConfig.MODEL_ID
        self.region_name = region_name
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client(
                service_name='bedrock-runtime',
                region_name=self.region_name,
            )
        return self._client

    @retry(
        retry=retry_if_exception_type(ClientError),
        wait=wait_exponential(min=1, max=30),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def _invoke_model(self, query: str, documents: List[str], top_n: int) -> List[Dict]:
        request_body = {
            "query": query,
            "documents": documents,
            "top_n": top_n,
            "api_version": 2,
        }

        response = self.client.invoke_model(
            modelId=self.model_id,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(request_body),
        )

        response_body = json.loads(response['body'].read())
        return response_body.get('results', [])

    def rerank(self, query: str, documents: List[str], top_n: int = 20) -> List[Dict]:
        """
        Rerank documents using Cohere Rerank v3.5 on Bedrock.

        Returns list of {"index": int, "relevance_score": float} sorted by score desc.
        """
        results = self._invoke_model(query=query, documents=documents, top_n=top_n)
        return sorted(results, key=lambda r: r['relevance_score'], reverse=True)


@dataclass
class RetrievedChunk:
    nct_id: str
    brief_title: str
    completion_year: Optional[int]
    chunk_type: str
    text_content: str
    relevance_score: float
    phase_normalized: Optional[str]
    overall_status: Optional[str]
    has_results: bool
    is_pivotal: bool


async def retrieve_trial_chunks(
    query: str,
    db_t: AsyncSession,
    embedder: CohereEmbedder,
    reranker: CohereReranker,
    chunk_type: Optional[str] = None,
    phase: Optional[List[str]] = None,
    has_results: Optional[bool] = None,
    is_pivotal: Optional[bool] = None,
    mesh_conditions: Optional[List[str]] = None,
    overall_status: Optional[List[str]] = None,
    study_type: Optional[str] = None,
    top_k_vector: int = 100,
    top_k_rerank: int = 20,
) -> List[RetrievedChunk]:
    """
    Two-stage retrieval: ANN vector search over filtered ctgov corpus, then Cohere rerank.

    Args:
        query:           Free-text query for embedding and reranking.
        db_t:            Async SQLAlchemy session for the my_trials schema.
        embedder:        CohereEmbedder instance (reuses existing Bedrock client).
        reranker:        CohereReranker instance (reuses existing Bedrock client).
        chunk_type:      Restrict candidates to a single semantic section
                         ('design_rationale', 'endpoints', 'eligibility',
                         'results_and_safety', 'context').
        phase:           Allowlist of phase_normalized values.
        has_results:     Filter to trials that have or lack posted results.
        is_pivotal:      Filter to pivotal (Phase 2/3+, treatment, n≥100) trials.
        mesh_conditions: Each term must appear in the trial's mesh_conditions array.
        overall_status:  Allowlist of overall_status values.
        study_type:      Exact match on study_type.
        top_k_vector:    ANN candidate pool size fed into the reranker.
        top_k_rerank:    Number of results returned after reranking.

    Returns:
        RetrievedChunk list sorted by relevance_score descending, length ≤ top_k_rerank.
    """
    query_vec = embedder.get_query_embedding(query)

    conditions = []
    if phase:
        conditions.append(CtgovContent.phase_normalized.in_(phase))
    if has_results is not None:
        conditions.append(CtgovContent.has_results == has_results)
    if is_pivotal is not None:
        conditions.append(CtgovContent.is_pivotal == is_pivotal)
    if overall_status:
        conditions.append(CtgovContent.overall_status.in_(overall_status))
    if study_type:
        conditions.append(CtgovContent.study_type == study_type)
    if mesh_conditions:
        # Array containment: every term in mesh_conditions must appear in the column.
        # Separate contains() calls are ANDed — use a single call with the full list
        # only when all terms must co-occur; separate calls if any single term suffices.
        for term in mesh_conditions:
            conditions.append(CtgovContent.mesh_conditions.contains([term]))

    emb_conditions = []
    if chunk_type:
        emb_conditions.append(CtgovContentEmbedding.chunk_type == chunk_type)

    stmt = (
        select(
            CtgovContentEmbedding.text_content,
            CtgovContentEmbedding.chunk_type,
            CtgovContent.nct_id,
            CtgovContent.title,
            CtgovContent.completion_year,
            CtgovContent.phase_normalized,
            CtgovContent.overall_status,
            CtgovContent.has_results,
            CtgovContent.is_pivotal,
            CtgovContentEmbedding.embedding.cosine_distance(query_vec).label('distance'),
        )
        .join(CtgovContent, CtgovContentEmbedding.ctgov_content_id == CtgovContent.id)
        .where(and_(*conditions, *emb_conditions))
        .order_by('distance')
        .limit(top_k_vector)
    )

    rows = (await db_t.execute(stmt)).all()

    if not rows:
        return []

    documents = [row.text_content for row in rows]
    rerank_results = reranker.rerank(query=query, documents=documents, top_n=top_k_rerank)

    ranked = [
        RetrievedChunk(
            nct_id=rows[r['index']].nct_id,
            brief_title=rows[r['index']].title or '',
            completion_year=rows[r['index']].completion_year,
            chunk_type=rows[r['index']].chunk_type,
            text_content=rows[r['index']].text_content,
            relevance_score=r['relevance_score'],
            phase_normalized=rows[r['index']].phase_normalized,
            overall_status=rows[r['index']].overall_status,
            has_results=rows[r['index']].has_results or False,
            is_pivotal=rows[r['index']].is_pivotal or False,
        )
        for r in rerank_results
    ]
    return ranked
