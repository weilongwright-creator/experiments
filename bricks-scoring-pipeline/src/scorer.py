from typing import Protocol

import pandas as pd
from google.cloud import bigquery

from . import bq


class Model(Protocol):
    model_id: str

    def predict(self, df: pd.DataFrame) -> pd.Series:
        ...


def run(client: bigquery.Client, brick_id: str, model: Model) -> int:
    """Load brick, score with model, write to staging table. Returns row count."""
    df = bq.load_brick(client, brick_id)
    scores: pd.Series = model.predict(df)
    return bq.write_staging(
        client,
        brick_id,
        model.model_id,
        ids=df["id"].tolist(),
        scores=scores.tolist(),
    )
