from contextlib import closing
from pathlib import Path
import sqlite3
from uuid import UUID

from qdrant_client.models import FieldCondition, Filter, MatchValue
from .db_setup import COLLECTION_NAME, QDRANT_PATH, get_client


def snapshots():
    db = sqlite3.connect(Path(QDRANT_PATH) / "sources.sqlite3")
    db.execute("""CREATE TABLE IF NOT EXISTS sources (
        project TEXT, path TEXT, folder TEXT, code TEXT, chunks INTEGER,
        PRIMARY KEY (project, path)
    )""")
    return db


def save_source(project, path, folder, code, chunks):
    with closing(snapshots()) as db, db:
        db.execute("INSERT OR REPLACE INTO sources VALUES (?, ?, ?, ?, ?)",
                   (project, path, folder, code, chunks))


def delete_project(project):
    client = get_client()
    if client.collection_exists(COLLECTION_NAME):
        client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=Filter(must=[
                FieldCondition(key="metadata.project_id", match=MatchValue(value=project))
            ]),
            wait=True,
        )
    with closing(snapshots()) as db, db:
        db.execute("DELETE FROM sources WHERE project = ?", (project,))


def payloads(fields, **filters):
    client = get_client()
    if not client.collection_exists(COLLECTION_NAME):
        return
    conditions = [FieldCondition(key=f"metadata.{key}", match=MatchValue(value=value))
                  for key, value in filters.items()]
    offset = None
    while True:
        points, offset = client.scroll(
            COLLECTION_NAME, offset=offset, limit=256, with_payload=fields, with_vectors=False,
            scroll_filter=Filter(must=conditions) if conditions else None,
        )
        for point in points:
            yield point.payload or {}
        if offset is None:
            return


def projects(project=None):
    groups = {}
    filters = {"project_id": project} if project else {}
    for payload in payloads(["metadata.project_id", "metadata.src_file"], **filters):
        metadata = payload.get("metadata", {})
        key, path = metadata.get("project_id"), metadata.get("src_file")
        if isinstance(key, str) and isinstance(path, str):
            files = groups.setdefault(key, {})
            files[path] = files.get(path, 0) + 1
    names = {}
    query = "SELECT project, path, folder, chunks FROM sources"
    with closing(snapshots()) as db:
        rows = db.execute(query + " WHERE project = ?", (project,)) if project else db.execute(query)
        for key, path, folder, chunks in rows:
            groups.setdefault(key, {})[path] = chunks
            if folder:
                names[key] = folder
    result = []
    for key, files in groups.items():
        try:
            if str(UUID(key)) != key:
                continue
        except ValueError:
            continue
        item = {"id": key, "name": names.get(key, min(files)), "count": len(files)}
        if project:
            item["files"] = [{"path": path, "chunks": chunks} for path, chunks in sorted(files.items())]
        result.append(item)
    return sorted(result, key=lambda item: (item["name"].casefold(), item["id"]))


def read_source(project, path):
    with closing(snapshots()) as db:
        row = db.execute("SELECT code FROM sources WHERE project = ? AND path = ?", (project, path)).fetchone()
    if row is not None:
        return {"code": row[0]}
    excerpts = [
        {"code": payload["code"], "line": payload.get("metadata", {}).get("start_line", 1)}
        for payload in payloads(["code", "metadata.start_line"], project_id=project, src_file=path)
        if isinstance(payload.get("code"), str)
    ]
    if excerpts:
        return {"excerpts": sorted(excerpts, key=lambda excerpt: excerpt["line"])}
