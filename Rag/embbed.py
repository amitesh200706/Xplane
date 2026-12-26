import json
import os
import uuid
from pathlib import Path
import pathspec
from qdrant_client.models import PointStruct, Filter, FieldCondition, MatchValue, FilterSelector, HasIdCondition
from Parser.Lexer import lexer
from Rag.cross_file import read_references
from Rag.db_setup import get_embedding_model, get_client

model = get_embedding_model()
client = get_client()
DEFAULT_IGNORES = [".git/", "__pycache__/", "venv/", ".venv/", "node_modules/", "dist/"]

def process_file(file_path, client, *, project_id, source_path):
    src_metadata, entities = lexer(file_path)
    references = read_references(file_path)
    entity_embeddings = [model.encode(f"{entity.code}\n{entity.identifier}") for entity in entities]
    points = []

    for entity, embedding in zip(entities, entity_embeddings):
        lookup = references.chunk_fields(entity) if references else {}
        if references and not points:
            lookup["module_exports"] = references.exports

        points.append(
            PointStruct(
                id=str(
                    uuid.uuid5(
                        uuid.NAMESPACE_DNS,
                        json.dumps([project_id, source_path, entity.id, entity.parent])
                    )
                ),

                vector=embedding,

                payload={
                    "chunk_id": entity.id,
                    "name": entity.name,
                    "code": entity.code,
                    "metadata": {
                        "type": entity.type,
                        "parent": entity.parent,
                        "identifier": entity.identifier,
                        "callee": entity.callee,
                        "start_line": entity.start_line,
                        "end_line": entity.end_line,
                        "depth": entity.depth,
                        "project_id": project_id,
                        "src_file": source_path,
                        "src_file_name": Path(source_path).name,
                        "imports": src_metadata.imports,
                        **lookup,
                        }
                }
            )
        )
    
    # Keep the previous chunks available until their replacements have been written.
    if points:
        client.upsert(collection_name="vector_DB", points=points, wait=True)

    client.delete(
        collection_name="vector_DB",
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(key="metadata.project_id", match=MatchValue(value=project_id)),
                    FieldCondition(
                        key="metadata.src_file",
                        match=MatchValue(value=source_path)
                    )
                ],
                must_not=[HasIdCondition(has_id=[p.id for p in points])] if points else None,
            )
        )
    )

    return len(points)

def iter_indexed_files(root, *, project_id):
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
                                        source_path=source_path)
            yield source_path, chunks_count


def process_directory(root, *, project_id):
    for _ in iter_indexed_files(root, project_id=project_id):
        pass

if __name__ == "__main__":
    client = get_client()
    file_path = "D:/untitled/Parser/Visitor.py"  # Replace with the actual file path
    root = Path(file_path).resolve().parents[1]
    process_file(file_path, client, project_id=str(uuid.uuid5(uuid.NAMESPACE_URL, root.as_uri())),
                 source_path=Path(file_path).relative_to(root).as_posix())
    client.close()
