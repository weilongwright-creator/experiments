import os

from google import genai
from google.genai import types

from tools import create_folder, list_files, list_folders, move_file

_SYSTEM_PROMPT = """You are a file organizer. Your job is to sort files in a folder into subfolders by type.

Work through this sequence:
1. Call list_files(".") to see what files exist at the top level
2. Decide on a folder structure based on file extensions (e.g. images/, documents/, code/, data/, misc/)
3. Call create_folder for each category you need
4. Call move_file for every file that belongs in a category
5. Leave files alone if you genuinely cannot categorize them

Rules:
- Never move files that are already inside a subfolder — only organize the top-level files
- Use lowercase folder names
- Stop when every top-level file has been moved or you've decided it stays put"""


def run(target_folder: str) -> str:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set")

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"{_SYSTEM_PROMPT}\n\nOrganize the folder: {target_folder}",
        config=types.GenerateContentConfig(
            tools=[list_files, list_folders, create_folder, move_file],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                maximum_remote_calls=50,
            ),
        ),
    )
    return response.text or ""
