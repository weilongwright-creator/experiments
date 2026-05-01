import os

from google import genai
from google.genai import types

from . import tools

_SYSTEM_PROMPT = """You are an orchestrator for a SDOH risk scoring pipeline.

Your job is to score all unscored bricks. Work through this sequence:
1. Call check_registry to find unscored (brick, model) pairs
2. For each brick that needs scoring, call fan_out_scoring — runs all models in parallel
3. Call verify_staging to confirm all staging tables look correct
4. Call merge_to_final to write the wide results table
5. Call mark_brick_complete to record completion in the registry

Process one brick at a time. Stop when all bricks are complete."""


def run(prompt: str = "Score all unscored bricks.") -> str:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set")

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"{_SYSTEM_PROMPT}\n\n{prompt}",
        config=types.GenerateContentConfig(
            tools=[
                tools.check_registry,
                tools.fan_out_scoring,
                tools.verify_staging,
                tools.merge_to_final,
                tools.mark_brick_complete,
            ],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                maximum_remote_calls=30,
            ),
        ),
    )
    return response.text or ""
