"""
Run the scoring pipeline agent.

Usage:
    export $(grep -v '^#' .env.local | xargs)
    export GEMINI_API_KEY=your-key
    python main.py
"""

from src.agent import run

if __name__ == "__main__":
    print(run())
