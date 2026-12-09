import __main__
import uuid, os
import pathspec
from qdrant_client.models import PointStruct, Filter, FieldCondition, MatchValue, FilterSelector
from Parser.Lexer import lexer
from Rag.db_setup import get_embedding_model, get_client

model = get_embedding_model()
client = get_client()
DEFAULT_IGNORES = [".git/", "__pycache__/", "venv/", ".venv/", "node_modules/", "dist/"]

def process_file(file_path, client):
    src_metadata, entities = lexer(file_path)
    entity_embeddings = [model.encode(f"{entity.code}\n{entity.identifier}") for entity in entities]
    points = []

    for entity, embedding in zip(entities, entity_embeddings):

        points.append(
            PointStruct(
                id=str(
                    uuid.uuid5(
                        uuid.NAMESPACE_DNS,
                        str(file_path) + str(entity.id) + str(entity.parent)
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
                        "src_file": src_metadata.file_path,
                        "src_file_name": src_metadata.file_name,
                        "imports": src_metadata.imports,
                        }
                }
            )
        )
    
    client.delete(
        collection_name="vector_DB",
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="metadata.src_file",
                        match=MatchValue(value=file_path)
                    )
                ]
            )
        )
    )

    if points:
        client.upsert(
            collection_name="vector_DB",
            points=points
        )

def process_directory(root):
    gitignore_path = os.path.join(root, ".gitignore")
    if os.path.exists(gitignore_path):
        with open(gitignore_path, "r") as f:
            spec = pathspec.GitIgnoreSpec.from_lines(f) 
    else:
        spec = pathspec.PathSpec.from_lines('gitignore', DEFAULT_IGNORES)
    
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not spec.match_file(os.path.relpath(os.path.join(dirpath, d), root))]
        for filename in filenames:
            if spec.match_file(os.path.relpath(os.path.join(dirpath, filename), root)):
                continue
            file_path = os.path.join(dirpath, filename)
            if not filename.endswith(".py"): continue
            process_file(file_path, client)       

if __name__ == "__main__":
    client = get_client()
    file_path = "D:/untitled/Parser/Visitor.py"  # Replace with the actual file path
    process_file(file_path, client)
    client.close()