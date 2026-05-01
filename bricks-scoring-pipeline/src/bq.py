import os

import google.auth.credentials
import pandas as pd
from google.api_core.client_options import ClientOptions
from google.cloud import bigquery

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "sdoh-dev")
DATASET = os.getenv("BQ_DATASET", "sdoh_mock")


def get_client() -> bigquery.Client:
    emulator_host = os.getenv("BIGQUERY_EMULATOR_HOST")
    if emulator_host:
        creds = google.auth.credentials.AnonymousCredentials()  # type: ignore[no-untyped-call]
        return bigquery.Client(
            project=PROJECT,
            credentials=creds,
            client_options=ClientOptions(api_endpoint=f"http://{emulator_host}"),
        )
    return bigquery.Client(project=PROJECT)


def load_brick(client: bigquery.Client, brick_id: str) -> pd.DataFrame:
    return client.query(
        f"SELECT * FROM `{PROJECT}.{DATASET}.{brick_id}`"
    ).to_dataframe()


def write_staging(
    client: bigquery.Client,
    brick_id: str,
    model_id: str,
    ids: list[str],
    scores: list[float],
) -> int:
    table = f"`{PROJECT}.{DATASET}.staging_{brick_id}_{model_id}`"
    structs = ", ".join(
        f"STRUCT('{i}' AS id, {s:.6f} AS score)"
        for i, s in zip(ids, scores)
    )
    client.query(f"""
        CREATE OR REPLACE TABLE {table} AS
        SELECT id, score AS {model_id}
        FROM UNNEST([{structs}]) AS t
    """).result()
    return len(ids)


def merge_to_final(
    client: bigquery.Client,
    brick_id: str,
    model_ids: list[str],
) -> int:
    result_table = f"`{PROJECT}.{DATASET}.results_{brick_id}`"
    aliases = [f"s{i}" for i in range(len(model_ids))]

    first_table = f"`{PROJECT}.{DATASET}.staging_{brick_id}_{model_ids[0]}`"
    join_clauses = "\n        ".join(
        f"JOIN `{PROJECT}.{DATASET}.staging_{brick_id}_{mid}` {alias} USING (id)"
        for mid, alias in zip(model_ids[1:], aliases[1:])
    )
    score_cols = ", ".join(
        f"{alias}.{mid}" for alias, mid in zip(aliases, model_ids)
    )

    client.query(f"""
        CREATE OR REPLACE TABLE {result_table} AS
        SELECT
            {aliases[0]}.id,
            '{brick_id}' AS brick_id,
            {score_cols},
            CURRENT_TIMESTAMP() AS scored_at
        FROM {first_table} {aliases[0]}
        {join_clauses}
    """).result()

    row = list(client.query(f"SELECT COUNT(*) AS n FROM {result_table}").result())[0]
    return int(row.n)
