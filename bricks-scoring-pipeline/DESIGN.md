# Bricks Scoring Pipeline — Design

## Problem

Every two months, a new **brick** (a BigQuery snapshot) is released containing social determinants of health (SDOH) and demographic data. Each brick must be scored by multiple pre-trained risk models. The output is a risk score per `id` (a unique person identifier) per model, written back to BigQuery.

The pipeline is **agentic**: a Gemini-powered agent orchestrates the end-to-end flow — determining what needs to be scored, dispatching model runs, and handling failures.

---

## Key Concepts

| Term | Meaning |
|---|---|
| **Brick** | A bi-monthly BigQuery snapshot of SDOH + demographic data |
| **id** | Unique person identifier; the unit of scoring |
| **Risk score** | A model's output for a given id — a column appended to the results |
| **Model run** | Applying one pre-trained model to one brick |

---

## Architecture

```
[New Brick in BQ]
       │
       ▼
[Agent: Orchestration Layer]
  - Detects unscored bricks
  - For each brick: fans out all model runs in parallel
  - Monitors all in-flight jobs
  - Retries failures, marks brick complete when all models finish
       │
       ├──────────────────────────────────┐
       ▼                                  ▼
[Scoring Job: Model A]          [Scoring Job: Model B]   ... (one per model)
  - Pull brick from BQ            - Pull brick from BQ
  - Run inference                 - Run inference
  - Write risk scores             - Write risk scores
       │                                  │
       └──────────────┬───────────────────┘
                      ▼
             [Results in BQ]
          id | brick_id | model_a_risk | model_b_risk | ... | scored_at
```

---

## Data Flow

1. Agent queries a **run registry** (a BQ table or metadata store) to find bricks that haven't been fully scored.
2. For each unscored brick, the agent fans out **all model runs in parallel** (one async job per model).
3. Each scoring job independently:
   - Reads the brick table from BQ
   - Downloads its pre-trained model artifact from GCS
   - Runs inference and writes its risk column to a staging location
4. Once all jobs complete, results are merged into a single wide results table keyed by `id` and `brick_id`, with one `{model_id}_risk` column per model.
5. Agent waits for all parallel jobs to finish, retries any that failed, then triggers the merge step.
6. A brick is only considered fully scored once **all models** have successfully written results and the wide table is merged.

---

## Decisions Made

| Decision | Choice |
|---|---|
| Output schema | Single wide table — one `{model_id}_risk` column per model, keyed by `id` + `brick_id` |
| Model artifacts | Mock models for now (no GCS artifacts); swap in real GCS-backed models later |
| Trigger | Manual invocation |
| Parallel job output | Each job writes to its own BQ staging table; merged into the final wide table once all jobs complete |
| Re-scoring | Allowed — re-run writes updated scores to the staging table, verify, then replace the final table |
| PII / sensitivity | Deferred — all data is mock for now |

## Re-scoring Flow

When a model is updated and a brick needs to be re-scored:

1. Run the new model job → writes to `staging.{brick_id}_{model_id}`
2. Agent verifies the staging output (row count, score distribution sanity checks)
3. On verification pass, the staging column replaces the corresponding `{model_id}_risk` column in the final wide table
4. Registry is updated with the new model version and timestamp

This means the final table always reflects the latest verified scores per model.

---

## Agent Responsibilities

The Gemini agent (via `google-genai`) is the orchestration brain. Its tool calls will wrap:

- **check_registry** — query which bricks are unscored or partially scored
- **fan_out_scoring** — dispatch all model runs for a brick in parallel, each writing to `staging.{brick_id}_{model_id}`
- **get_job_statuses** — check the status of all in-flight jobs for a brick
- **retry_job** — re-trigger a failed model run
- **verify_staging** — sanity-check a staging table (row count vs brick, score distribution)
- **merge_to_final** — merge all verified staging columns into the final wide results table
- **mark_brick_complete** — update the registry with model versions and timestamp

The agent loop per brick:
1. Call `fan_out_scoring` → get back a list of job IDs
2. Poll `get_job_statuses` until all jobs are terminal (done or failed)
3. Call `retry_job` on any failures (up to N retries)
4. Call `verify_staging` on each completed job's staging table
5. Call `merge_to_final` once all staging tables pass verification
6. Call `mark_brick_complete`

This keeps business logic (what to run, fan-out, verify, retry decisions) in the agent and mechanics of scoring in the scoring layer.
