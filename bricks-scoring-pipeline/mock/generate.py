"""
Generates mock SDOH brick data as a YAML seed file for the BQ emulator.

Usage:
    python -m mock.generate        # writes mock/seed.yaml
    python -m mock.generate --show  # prints a sample row from each brick

The seed file is mounted into the BQ emulator container at startup via docker-compose.
Re-run this script and `docker compose restart bigquery` to reset data.
"""

import argparse
import os
import random
import string
from typing import Any

import yaml

BRICKS = ["brick_2024_01", "brick_2024_03"]
ROWS_PER_BRICK = 250
PROJECT = "sdoh-dev"
DATASET = "sdoh_mock"

INCOME_LEVELS = ["low", "medium", "high"]
EDUCATION_LEVELS = ["less_than_hs", "hs", "some_college", "college_plus"]
HOUSING_STATUSES = ["owned", "rented", "unstable", "unhoused"]
EMPLOYMENT_STATUSES = ["employed", "part_time", "unemployed", "disabled"]

COLUMNS = [
    {"name": "id", "type": "STRING"},
    {"name": "age", "type": "INT64"},
    {"name": "income_level", "type": "STRING"},
    {"name": "education_level", "type": "STRING"},
    {"name": "housing_status", "type": "STRING"},
    {"name": "employment_status", "type": "STRING"},
    {"name": "food_access_score", "type": "FLOAT64"},
    {"name": "healthcare_access_score", "type": "FLOAT64"},
    {"name": "transportation_score", "type": "FLOAT64"},
]


def _random_id(rng: random.Random) -> str:
    return "".join(rng.choices(string.ascii_uppercase + string.digits, k=8))


def _generate_brick(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    rows = []
    for _ in range(ROWS_PER_BRICK):
        rows.append({
            "id": _random_id(rng),
            "age": rng.randint(18, 85),
            "income_level": rng.choice(INCOME_LEVELS),
            "education_level": rng.choice(EDUCATION_LEVELS),
            "housing_status": rng.choice(HOUSING_STATUSES),
            "employment_status": rng.choice(EMPLOYMENT_STATUSES),
            "food_access_score": round(rng.uniform(0, 10), 1),
            "healthcare_access_score": round(rng.uniform(0, 10), 1),
            "transportation_score": round(rng.uniform(0, 10), 1),
        })
    return rows


def build_seed() -> dict[str, Any]:
    tables = []
    for i, brick_name in enumerate(BRICKS):
        tables.append({
            "id": brick_name,
            "columns": COLUMNS,
            "data": _generate_brick(seed=i),
        })

    return {
        "projects": [{
            "id": PROJECT,
            "datasets": [{
                "id": DATASET,
                "tables": tables,
            }],
        }],
    }


def run(show: bool = False) -> None:
    seed = build_seed()
    out_path = os.path.join(os.path.dirname(__file__), "seed.yaml")
    with open(out_path, "w") as f:
        yaml.dump(seed, f, default_flow_style=False, sort_keys=False)
    print(f"Wrote {out_path}")

    if show:
        for brick in seed["projects"][0]["datasets"][0]["tables"]:
            print(f"\n{brick['id']} — sample row:")
            print(brick["data"][0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    run(show=args.show)
