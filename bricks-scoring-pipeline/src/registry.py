from google.cloud import bigquery

from . import bq

_TABLE = f"`{bq.PROJECT}.{bq.DATASET}.run_registry`"


def ensure(client: bigquery.Client) -> None:
    try:
        client.query(f"""
            CREATE TABLE IF NOT EXISTS {_TABLE} (
                brick_id  STRING    NOT NULL,
                model_id  STRING    NOT NULL,
                status    STRING    NOT NULL,
                row_count INT64,
                updated_at TIMESTAMP
            )
        """).result()
    except Exception as e:
        if "duplicate" not in str(e).lower() and "already exists" not in str(e).lower():
            raise


def get_unscored(
    client: bigquery.Client,
    brick_ids: list[str],
    model_ids: list[str],
) -> list[tuple[str, str]]:
    rows = client.query(f"""
        SELECT brick_id, model_id
        FROM {_TABLE}
        WHERE status = 'completed'
    """).result()
    completed = {(r.brick_id, r.model_id) for r in rows}
    return [(b, m) for b in brick_ids for m in model_ids if (b, m) not in completed]


def upsert(
    client: bigquery.Client,
    brick_id: str,
    model_id: str,
    status: str,
    row_count: int | None = None,
) -> None:
    if row_count is None:
        existing = list(client.query(f"""
            SELECT row_count FROM {_TABLE}
            WHERE brick_id = '{brick_id}' AND model_id = '{model_id}'
        """).result())
        if existing and existing[0].row_count is not None:
            row_count = existing[0].row_count
    rc = str(row_count) if row_count is not None else "NULL"
    client.query(f"""
        DELETE FROM {_TABLE}
        WHERE brick_id = '{brick_id}' AND model_id = '{model_id}'
    """).result()
    client.query(f"""
        INSERT INTO {_TABLE} (brick_id, model_id, status, row_count, updated_at)
        VALUES ('{brick_id}', '{model_id}', '{status}', {rc}, CURRENT_TIMESTAMP())
    """).result()
