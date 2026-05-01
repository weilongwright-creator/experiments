# Bricks Scoring Pipeline

An agentic pipeline that scores social determinants of health (SDOH) data releases against multiple pre-trained risk models. Every two months a new **brick** (a BigQuery snapshot) is released. A Gemini-powered agent orchestrates parallel scoring jobs across all models and writes a single wide results table with one risk column per model, keyed by person identifier (`id`).

## Concepts

| Term | Meaning |
|---|---|
| **Brick** | A bi-monthly BigQuery snapshot of SDOH + demographic data |
| **id** | Unique person identifier — the unit of scoring |
| **Risk score** | A 0–1 float output per id from one model |
| **Staging table** | Temporary BQ table holding one model's scores before merge |
| **Registry** | BQ table tracking the status of every (brick, model) run |

## Prerequisites

- Python 3.11+
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- A Gemini API key — get one at [aistudio.google.com](https://aistudio.google.com)

## First-time setup

**1. Create a virtual environment and install dependencies**

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

**2. Copy the environment file and add your Gemini API key**

```bash
cp .env.example .env.local
```

Edit `.env.local` and set `GEMINI_API_KEY=your-key`. The other values point at the local BigQuery emulator and need no changes for development.

**3. Generate mock data**

```bash
.venv/bin/python3 -m mock.generate
```

This writes `mock/seed.yaml` — the data the emulator loads at startup. Re-run this any time you want to reset the data.

**4. Start the BigQuery emulator**

```bash
docker compose up -d
```

The emulator starts on `localhost:9050` with two bricks preloaded: `brick_2024_01` and `brick_2024_03`, each with 250 rows.

**5. Verify the emulator is ready**

```bash
curl -s http://localhost:9050/bigquery/v2/projects/sdoh-dev/datasets/sdoh_mock/tables \
  | python3 -c "import sys,json; [print(t['tableReference']['tableId']) for t in json.load(sys.stdin).get('tables',[])]"
```

Expected output:
```
brick_2024_01
brick_2024_03
```

## Running the pipeline

```bash
export $(grep -v '^#' .env.local | xargs)
python main.py
```

The agent will:
1. Check the registry for unscored bricks
2. Fan out all three models in parallel for each brick
3. Verify each staging table (row count, score range)
4. Merge staging tables into a single wide results table
5. Mark each brick complete in the registry

Results land in `sdoh_mock.results_{brick_id}` with columns: `id`, `brick_id`, `housing_risk`, `economic_risk`, `health_access_risk`, `scored_at`.

## Daily development workflow

Start the emulator before doing any work:

```bash
docker compose up -d
```

Stop it when you're done:

```bash
docker compose down
```

To reset all data and re-run from scratch:

```bash
.venv/bin/python3 -m mock.generate
docker compose restart bigquery
python main.py
```

## Linting and type checking

```bash
.venv/bin/ruff check mock/ src/ main.py
.venv/bin/mypy mock/ src/ main.py
```

## Mock data schema

Each brick table has the following columns:

| Column | Type | Description |
|---|---|---|
| `id` | STRING | Unique person identifier |
| `age` | INT64 | Age in years (18–85) |
| `income_level` | STRING | `low` / `medium` / `high` |
| `education_level` | STRING | `less_than_hs` / `hs` / `some_college` / `college_plus` |
| `housing_status` | STRING | `owned` / `rented` / `unstable` / `unhoused` |
| `employment_status` | STRING | `employed` / `part_time` / `unemployed` / `disabled` |
| `food_access_score` | FLOAT64 | 0–10, higher is better |
| `healthcare_access_score` | FLOAT64 | 0–10, higher is better |
| `transportation_score` | FLOAT64 | 0–10, higher is better |

## Mock models

Three mock models live in `mock/models.py`. Each implements `predict(df) -> pd.Series` returning a 0–1 risk score per row.

| Model | `model_id` | Inputs |
|---|---|---|
| `HousingRiskModel` | `housing_risk` | `housing_status`, `income_level` |
| `EconomicRiskModel` | `economic_risk` | `employment_status`, `income_level` |
| `HealthAccessRiskModel` | `health_access_risk` | `healthcare_access_score`, `age` |

## Project structure

```
bricks-scoring-pipeline/
├── main.py                # Entry point — runs the agent
├── docker-compose.yml     # BQ emulator (localhost:9050)
├── pyproject.toml         # Python dependencies
├── .env.example           # Environment variable template
├── DESIGN.md              # Architecture and decisions
├── mock/
│   ├── generate.py        # Generates mock/seed.yaml
│   └── models.py          # Three mock risk models
└── src/
    ├── agent.py           # Gemini agent — orchestration loop
    ├── tools.py           # Agent-facing tool functions
    ├── scorer.py          # Single-model scoring job
    ├── registry.py        # Run registry (BQ table)
    └── bq.py              # BQ client + data operations
```
