import shutil
import sys
from pathlib import Path

import tools as tool_module
from agent import run


def reset(target: Path) -> None:
    for file in target.rglob("*"):
        if file.is_file() and file.parent != target:
            file.rename(target / file.name)
    for entry in target.iterdir():
        if entry.is_dir():
            shutil.rmtree(entry)
    print(f"Reset: {target}")


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--reset":
        target = Path(sys.argv[2]).resolve()
        if not target.is_dir():
            print(f"Error: {target} is not a directory")
            sys.exit(1)
        reset(target)
        return

    if len(sys.argv) != 2:
        print("Usage: python main.py <folder>")
        print("       python main.py --reset <folder>")
        sys.exit(1)

    target = Path(sys.argv[1]).resolve()
    if not target.is_dir():
        print(f"Error: {target} is not a directory")
        sys.exit(1)

    print(f"Organizing: {target}")
    print("-" * 40)
    tool_module.set_root(str(target))
    result = run(str(target))
    print("-" * 40)
    print(result)


if __name__ == "__main__":
    main()
