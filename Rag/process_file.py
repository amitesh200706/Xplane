import json
import os
import uuid
from pathlib import Path
import pathspec
from qdrant_client.models import PointStruct, Filter, FieldCondition, MatchValue, FilterSelector, HasIdCondition
from Parser.Lexer import lexer
from Rag.cross_file import read_references
from Rag.db_setup import get_embedding_model, get_client
from Rag.indexed_projects import save_source

model = get_embedding_model()
client = get_client()
DEFAULT_IGNORES = [".git/", "__pycache__/", "venv/", ".venv/", "node_modules/", "dist/"]

def process_file(file_path, client, *, project_id, source_path, folder_name=None):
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

    save_source(project_id, source_path, folder_name, Path(file_path).read_bytes().decode("utf-8"), len(points))
    return len(points)


