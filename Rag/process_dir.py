import os
import uuid
from pathlib import Path
import pathspec
from .db_setup import get_embedding_model, get_client
from .process_file import process_file

model = get_embedding_model()
client = get_client()
DEFAULT_IGNORES = [".git/", "__pycache__/", "venv/", ".venv/", "node_modules/", "dist/"]

def iter_indexed_files(root, *, project_id, folder_name=None):
    gitignore_path = os.path.join(root, ".gitignore")
    if os.path.exists(gitignore_path):
        with open(gitignore_path, "r") as f:
            spec = pathspec.GitIgnoreSpec.from_lines(f) 
    else:
        spec = pathspec.GitIgnoreSpec.from_lines(DEFAULT_IGNORES)
    
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not spec.match_file(os.path.relpath(os.path.join(dirpath, d), root))]
        for filename in filenames:
            if spec.match_file(os.path.relpath(os.path.join(dirpath, filename), root)):
                continue
            file_path = os.path.join(dirpath, filename)
            if not filename.endswith(".py"): continue
            source_path = Path(file_path).relative_to(root).as_posix()
            chunks_count = process_file(file_path, client, project_id=project_id,
                                        source_path=source_path, folder_name=folder_name)
            yield source_path, chunks_count


def process_directory(root, *, project_id, folder_name=None):
    for _ in iter_indexed_files(root, project_id=project_id, folder_name=folder_name):
        pass

if __name__ == "__main__":
    client = get_client()
    file_path = "D:/untitled/Parser/Visitor.py"  # Replace with the actual file path
    root = Path(file_path).resolve().parents[1]
    process_file(file_path, client, project_id=str(uuid.uuid5(uuid.NAMESPACE_URL, root.as_uri())),
                 source_path=Path(file_path).relative_to(root).as_posix())
    client.close()
