from pathlib import Path
from qdrant_client.models import Filter, FieldCondition, MatchValue
from Rag.db_setup import get_embedding_model, get_client

model = get_embedding_model()
client = get_client()

# def resolve_callee(symbol, caller_src_file, candidates, file_imports_lookup):
#     # tier 1: same file
#     same_file = [c for c in candidates if c.payload["metadata"]["src_file"] == caller_src_file]
#     if len(same_file) == 1:
#         return same_file[0], "same_file"

#     # tier 2: import-matched
#     caller_imports = file_imports_lookup.get(caller_src_file, [])
#     imported_modules = {imp["module"].split(".")[-1] for imp in caller_imports}  # last segment, e.g. "utils" from "pkg.utils"
#     import_matched = [
#         c for c in candidates
#         if Path(c.payload["metadata"]["src_file_name"]).stem in imported_modules
#     ]
#     if len(import_matched) == 1:
#         return import_matched[0], "import_matched"

#     # tier 3: ambiguous — return all, flagged
#     return candidates, "ambiguous"


def imp_file_name(callee, src_file, imports):
    for imp in imports:
        if imp["kind"] == "import":
            continue
    
        if callee not in imp.get("names", []):
            continue
        
        module_path = Path(*imp["module"].split(".")).with_suffix(".py")
        
        if src_file.endswith(str(module_path)):
            return str(Path(src_file))
        
    return None
        


def get_called_chunks(retrieved_chunk):

    called_chunk = []

    for callee in retrieved_chunk.get("metadata", {}).get("callee", []):
        chunk_src_file = retrieved_chunk.get("metadata", {}).get("src_file", "")
        point,_ = client.scroll(
            collection_name="vector_DB",
            scroll_filter=Filter(
                must=[FieldCondition(
                        key="metadata.identifier",
                        match=MatchValue(
                            value=callee
                        )
                    ),
                      FieldCondition(
                          key="metadata.src_file",
                          match=MatchValue(
                              value=chunk_src_file
                          )
                      )
                          
                ]
            )   , limit=1, with_payload=True
        )
        if point:
            called_chunk.append(point[0].payload)
            continue
            
        if not point:
            file_path = imp_file_name(callee, retrieved_chunk.get("metadata", {}).get("src_file", ""), retrieved_chunk.get("metadata", {}).get("imports", []))
            
            if not file_path:
                continue
            
            point,_ = client.scroll(
                collection_name="vector_DB",
                scroll_filter=Filter(
                    must=[FieldCondition(
                            key="metadata.src_file",
                            match=MatchValue(
                                value=file_path
                            )
                    )
                    ]
                )
            )
            
        if point:
            called_chunk.append(point[0].payload)

    return called_chunk


def returnable_chunk(code: str):

    try:
        query_embedding = model.encode(code)

        results = client.query_points(
            collection_name="vector_DB",
            query=query_embedding,
            limit=5
        ).points

        retrieved_chunks = []

        for point in results:
            retrieved_chunks.append({
                "score": point.score,
                "code": point.payload.get("code", code),
                "metadata": {
                    "name": point.payload.get("name", "N/A"),
                    "type": point.payload.get("metadata", {}).get("type", "N/A"),
                    "src_file": point.payload.get("metadata", {}).get("src_file", "N/A"),
                    "start_line": point.payload.get("metadata", {}).get("start_line", 1),
                    "end_line": point.payload.get("metadata", {}).get("end_line", 1),
                    "callee": point.payload.get("metadata", {}).get("callee", []),
                    "imports": point.payload.get("metadata", {}).get("imports", []),
                }
            })
        
        retrieved_chunk = retrieved_chunks[0]

        related_chunks = get_called_chunks(retrieved_chunk)

        return (
            f"The retrieved code chunk is:\n"
            f"{retrieved_chunk['code']}\n\n"

            f"The metadata for the retrieved chunk is:\n"
            f"{retrieved_chunk['metadata']}\n\n"

            f"The related chunks for better context are:\n"
            f"{[chunk['code'] for chunk in related_chunks]}"
        )    
    
    except Exception as e:
        print("Qdrant lookup exception (falling back to direct snippet):", e)
        return f"Code snippet:\n{code}"


if __name__ == "__main__":
    returnable = returnable_chunk("""def get_callee(node):
    if node.type == "call":
        return get_identifier(node)

    for child in node.children:
        result = get_callee(child)
        if result is not None:
            return result

    return None""")
    
    print(returnable)
