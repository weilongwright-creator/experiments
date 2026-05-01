import json
import os
import shutil
from datetime import datetime
from pathlib import Path

# The agent is only allowed to touch files inside this root.
# Set before calling any tool.
_root: Path | None = None


def set_root(path: str) -> None:
    global _root
    _root = Path(path).resolve()


def _safe(path: str) -> Path:
    """Resolve path and ensure it stays inside _root."""
    resolved = (_root / path).resolve()
    if _root not in resolved.parents and resolved != _root:
        raise ValueError(f"Path {path!r} is outside the target folder")
    return resolved


def list_files(subfolder: str = ".") -> str:
    """List files (not directories) in subfolder, relative to the target folder.

    Returns a JSON array of objects with name, extension, size_bytes, and modified fields.
    Pass "." to list the top-level target folder.
    """
    folder = _safe(subfolder)
    if not folder.is_dir():
        return json.dumps({"error": f"{subfolder!r} is not a directory"})

    files = []
    for entry in sorted(folder.iterdir()):
        if entry.is_file():
            stat = entry.stat()
            files.append({
                "name": entry.name,
                "extension": entry.suffix.lower(),
                "size_bytes": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            })
    print(f"  scanning   {subfolder}  →  {len(files)} file(s) found")
    return json.dumps(files)


def list_folders(subfolder: str = ".") -> str:
    """List subdirectories inside subfolder, relative to the target folder.

    Returns a JSON array of folder names.
    """
    folder = _safe(subfolder)
    if not folder.is_dir():
        return json.dumps({"error": f"{subfolder!r} is not a directory"})

    folders = [e.name for e in sorted(folder.iterdir()) if e.is_dir()]
    print(f"  scanning   {subfolder}  →  {len(folders)} folder(s) found")
    return json.dumps(folders)


def create_folder(name: str) -> str:
    """Create a subfolder inside the target folder.

    Returns a JSON confirmation.
    """
    path = _safe(name)
    path.mkdir(parents=True, exist_ok=True)
    print(f"  created    {name}/")
    return json.dumps({"created": name})


def move_file(filename: str, destination_folder: str) -> str:
    """Move a file from the top-level target folder into destination_folder.

    Both paths are relative to the target folder.
    Returns a JSON confirmation or error.
    """
    src = _safe(filename)
    dst_dir = _safe(destination_folder)

    if not src.is_file():
        return json.dumps({"error": f"{filename!r} is not a file"})
    if not dst_dir.is_dir():
        return json.dumps({"error": f"{destination_folder!r} does not exist — call create_folder first"})

    dst = dst_dir / src.name
    shutil.move(str(src), str(dst))
    print(f"  moved      {filename}  →  {destination_folder}/")
    return json.dumps({"moved": filename, "to": destination_folder})
