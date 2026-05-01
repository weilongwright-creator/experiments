import json
from concurrent.futures import ThreadPoolExecutor, as_completed

from google.cloud import bigquery

from mock.models import ALL_MODELS

from . import bq, registry, scorer
from .scorer import Model

_MODELS: dict[str, Model] = {m.model_id: m for m in ALL_MODELS}  # type: ignore[misc, attr-defined]
_MODEL_IDS = list(_MODELS.keys())
_BRICK_IDS = ["brick_2024_01", "brick_2024_03"]

_client: bigquery.Client | None = None


def _get_client() -> bigquery.Client:
    global _client
    if _client is None:
        _client = bq.get_client()
        registry.ensure(_client)
    return _client


def check_registry() -> str:
    """Check which (brick, model) pairs have not yet been scored.

    Returns a JSON list of objects with brick_id and model_id fields.
    """
    client = _get_client()
    unscored = registry.get_unscored(client, _BRICK_IDS, _MODEL_IDS)
    return json.dumps([{"brick_id": b, "model_id": m} for b, m in unscored])


def fan_out_scoring(brick_id: str) -> str:
    """Score a brick with all models in parallel.

    Runs all models concurrently and writes each result to its own staging table.
    Returns a JSON object mapping model_id to status (staged or failed).
    """
    client = _get_client()

    def _score(model_id: str) -> tuple[str, str]:
        try:
            registry.upsert(client, brick_id, model_id, "running")
            count = scorer.run(client, brick_id, _MODELS[model_id])
            registry.upsert(client, brick_id, model_id, "staged", count)
            return model_id, "staged"
        except Exception as exc:
            registry.upsert(client, brick_id, model_id, "failed")
            return model_id, f"failed: {exc}"

    results: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=len(_MODEL_IDS)) as pool:
        futures = {pool.submit(_score, mid): mid for mid in _MODEL_IDS}
        for future in as_completed(futures):
            model_id, status = future.result()
            results[model_id] = status

    return json.dumps(results)


def verify_staging(brick_id: str) -> str:
    """Verify staging tables for a brick after scoring.

    Checks that each staging table has the correct row count and scores are in [0, 1].
    Returns a JSON object with per-model verification results.
    """
    client = _get_client()
    brick_count = list(
        client.query(
            f"SELECT COUNT(*) AS n FROM `{bq.PROJECT}.{bq.DATASET}.{brick_id}`"
        ).result()
    )[0].n

    summary: dict[str, object] = {}
    for model_id in _MODEL_IDS:
        table = f"`{bq.PROJECT}.{bq.DATASET}.staging_{brick_id}_{model_id}`"
        try:
            row = list(client.query(f"""
                SELECT
                    COUNT(*) AS n,
                    MIN({model_id}) AS min_score,
                    MAX({model_id}) AS max_score
                FROM {table}
            """).result())[0]
            ok = (
                row.n == brick_count
                and 0.0 <= float(row.min_score) <= float(row.max_score) <= 1.0
            )
            summary[model_id] = {
                "rows": row.n,
                "min": round(float(row.min_score), 4),
                "max": round(float(row.max_score), 4),
                "ok": ok,
            }
        except Exception as exc:
            summary[model_id] = {"error": str(exc)}

    return json.dumps(summary)


def merge_to_final(brick_id: str) -> str:
    """Merge all staging tables for a brick into a single wide results table.

    The results table has one risk column per model keyed by id and brick_id.
    Returns a JSON object with the brick_id and number of rows written.
    """
    client = _get_client()
    count = bq.merge_to_final(client, brick_id, _MODEL_IDS)
    return json.dumps({"brick_id": brick_id, "rows_written": count})


def mark_brick_complete(brick_id: str) -> str:
    """Mark all models for a brick as completed in the run registry.

    Call this after merge_to_final succeeds.
    Returns a JSON confirmation.
    """
    client = _get_client()
    for model_id in _MODEL_IDS:
        registry.upsert(client, brick_id, model_id, "completed")
    return json.dumps({"brick_id": brick_id, "status": "completed"})
