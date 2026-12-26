from qdrant_client.models import Filter, FieldCondition, MatchValue, Range
from Rag.db_setup import COLLECTION_NAME, get_embedding_model, get_client
from Rag.cross_file import resolve_calls


def matches(field, value):
    return FieldCondition(key=f"metadata.{field}", match=MatchValue(value=value))


def selected_chunk(client, project_id, source_path, start_line, end_line):
    conditions = [
        matches("project_id", project_id), matches("src_file", source_path),
        FieldCondition(key="metadata.start_line", range=Range(lte=start_line)),
        FieldCondition(key="metadata.end_line", range=Range(gte=end_line)),
    ]
    offset = None
    candidates = []
    while True:
        points, offset = client.scroll(collection_name=COLLECTION_NAME,
                                       scroll_filter=Filter(must=conditions), offset=offset)
        candidates.extend(point.payload for point in points)
        if offset is None:
            break

    def selection_rank(chunk):
        meta = chunk["metadata"]
        return (meta["end_line"] - meta["start_line"], not chunk.get("code"), -meta["depth"])

    return min(candidates, key=selection_rank, default=None)


def get_called_chunks(client, chunk, project_id):
    metadata = chunk["metadata"]
    if "call_refs" in metadata:
        def load_file(path):
            conditions = [matches("project_id", project_id), matches("src_file", path)]
            offset = None
            while True:
                points, offset = client.scroll(
                    collection_name=COLLECTION_NAME, scroll_filter=Filter(must=conditions),
                    offset=offset, limit=128,
                )
                yield from (point.payload for point in points)
                if offset is None:
                    break

        return resolve_calls(chunk, load_file)

    # Chunks indexed before qualified call references were added.
    related = []
    for callee in dict.fromkeys(metadata.get("callee", [])):
        paths = [metadata["src_file"]]
        for imp in metadata.get("imports", []):
            if callee in imp.get("names", []) and imp.get("module"):
                paths.append(imp["module"].replace(".", "/") + ".py")
        for path in paths:
            points, _ = client.scroll(
                collection_name=COLLECTION_NAME, limit=1,
                scroll_filter=Filter(must=[
                    matches("project_id", project_id), matches("src_file", path),
                    matches("identifier", callee),
                ]),
            )
            if points:
                related.append(points[0].payload)
                break
    return related


def returnable_chunk(code, *, project_id=None, source_path=None, start_line=None, end_line=None):
    fallback = f"Code snippet:\n{code}"
    if not project_id:
        return fallback

    try:
        client = get_client()
        chunk = None
        if source_path and start_line and end_line and 0 < start_line <= end_line:
            chunk = selected_chunk(client, project_id, source_path, start_line, end_line)
        if chunk is None:
            points = client.query_points(
                collection_name=COLLECTION_NAME, query=get_embedding_model().encode(code),
                query_filter=Filter(must=[matches("project_id", project_id)]), limit=1,
            ).points
            if not points:
                return fallback
            chunk = points[0].payload

        related = get_called_chunks(client, chunk, project_id)
        context = [
            f"{item['metadata']['src_file']}:{item['metadata'].get('start_line', '?')}\n"
            f"{item['name']}\n{item.get('code') or ''}"
            for item in related
        ]
        metadata = {k: v for k, v in chunk["metadata"].items()
                    if k not in {"call_refs", "module_exports"}}
        return (
            f"The retrieved code chunk is:\n{chunk.get('code') or chunk['name']}\n\n"
            f"The metadata for the retrieved chunk is:\n{metadata}\n\n"
            "The related chunks for better context are:\n" + "\n\n".join(context)
        )
    except Exception as e:
        print("Qdrant lookup exception (falling back to direct snippet):", e)
        return fallback
