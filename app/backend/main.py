from fastapi import Depends, FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, SecretStr, StringConstraints
from typing import Annotated, List
from dotenv import load_dotenv
from contextlib import asynccontextmanager

import asyncio
import json
import logging
import os
import tempfile
from pathlib import Path, PureWindowsPath
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL
import uvicorn

from Rag.db_setup import update_db
from Rag.process_file import process_file
from Rag.indexed_projects import delete_project, projects, read_source
from Rag.process_dir import iter_indexed_files, process_directory
from llm import explain_code_async, LLMConfigError, LLMError, LLMProviderError
from llm.config import LLMSettings
from llm.models import get_chat_models, get_provider_api_key, get_providers, save_provider_api_key
from .roots_val import init_db, get_roots, is_trusted

load_dotenv()

class DirectoryPath(BaseModel):
    path: str
    project_id: UUID | None = None

class CodeSelection(BaseModel):
    code: str
    project_id: UUID | None = None
    source_path: str | None = None

    startLine: int
    startColumn: int

    endLine: int
    endColumn: int
    model: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

class ProviderRequest(BaseModel):
    api_key: SecretStr

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(lifespan=lifespan)
logger = logging.getLogger(__name__)
streaming_projects = set()
MAX_UPLOAD_FILE_BYTES = 5 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 64 * 1024

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

app.add_middleware(CORSMiddleware, allow_origins= origins, allow_methods=["*"], allow_headers=["*"])


@app.get("/")
@app.get("/health")
def home():
    return {"message": "You are live"}

def relative_source_path(name):
    path = PureWindowsPath(name or "")
    if path.anchor or not path.parts or ".." in path.parts or any(":" in part for part in path.parts):
        raise HTTPException(status_code=400, detail="Expected a project-relative file path")
    return path.as_posix()


@app.get("/trusted-roots")
async def list_roots():
    return get_roots()


def require_local_reader(request: Request):
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    origin = request.headers.get("origin")
    if (not request.client or request.client.host not in local_hosts or
            request.url.hostname not in local_hosts or (origin and origin not in origins)):
        raise HTTPException(403, "Saved projects are available on the local machine.")


@app.get("/indexed-projects", dependencies=[Depends(require_local_reader)])
async def list_indexed_projects():
    return projects()


@app.get("/indexed-projects/{project_id}", dependencies=[Depends(require_local_reader)])
async def open_indexed_project(project_id: UUID):
    found = projects(str(project_id))
    if not found:
        raise HTTPException(404, "Indexed project was not found.")
    return found[0]


@app.get("/indexed-projects/{project_id}/source", dependencies=[Depends(require_local_reader)])
async def open_indexed_source(project_id: UUID, path: str):
    source = read_source(str(project_id), path)
    if source is None:
        raise HTTPException(404, "Indexed file was not found.")
    return source


@app.delete("/indexed-projects/{project_id}", status_code=204, dependencies=[Depends(require_local_reader)])
async def delete_indexed_project(project_id: UUID):
    project = str(project_id)
    if project in streaming_projects:
        raise HTTPException(409, "Wait for this project to finish indexing before deleting it.")
    delete_project(project)


def python_upload_path(name: str | None) -> str:
    path = relative_source_path(name)
    if not path.endswith(".py"):
        raise HTTPException(415, "Only .py files can be uploaded.")
    return path


async def copy_upload(file: UploadFile, destination: Path) -> None:
    total_bytes = 0
    with destination.open("wb") as output:
        while chunk := await file.read(UPLOAD_CHUNK_BYTES):
            total_bytes += len(chunk)
            if total_bytes > MAX_UPLOAD_FILE_BYTES:
                raise HTTPException(413, f"{file.filename} exceeds the 5 MiB per-file upload limit.")
            output.write(chunk)


@app.post("/upload")
async def upload(file: UploadFile = File(...), project_id: UUID | None = Form(None),
                 source_path: str | None = Form(None)):
    project = str(project_id or uuid4())
    upload_path = python_upload_path(file.filename)
    source_path = python_upload_path(source_path) if source_path else upload_path

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir) / "source.py"
        await copy_upload(file, temp_path)
        client = update_db()

        chunks_count = process_file(
            str(temp_path),
            client, project_id=project, source_path=source_path
        )

        return {
            "filename": file.filename,
            "project_id": project,
            "source_path": source_path,
            "code": temp_path.read_bytes().decode("utf-8"),
            "chunks_count": chunks_count
        }


def temporary_upload_directory():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield temp_dir


async def directory_progress(root, project_id, folder_name=None):
    if project_id in streaming_projects:
        yield json.dumps({"error": "This project is already being indexed."}) + "\n"
        return
    streaming_projects.add(project_id)
    try:
        for path, chunks_count in iter_indexed_files(root, project_id=project_id, folder_name=folder_name):
            yield json.dumps({"source_path": path, "chunks_count": chunks_count}) + "\n"
            # Let the server handle other requests between files while keeping indexing on one thread.
            await asyncio.sleep(0)
    except Exception:
        logger.exception("Could not finish indexing the uploaded folder")
        yield json.dumps({"error": "Could not finish indexing the folder."}) + "\n"
        return
    finally:
        streaming_projects.discard(project_id)

    yield json.dumps({"status": "processed"}) + "\n"


@app.post("/upload-directory")
async def upload_directory(files: List[UploadFile] = File(...), project_id: UUID | None = Form(None),
                           folder_name: str | None = Form(None),
                           stream: bool = False, temp_dir: str = Depends(temporary_upload_directory)):
    project = str(project_id or uuid4())
    saved_files = [python_upload_path(file.filename) for file in files]
    for file, rel_path in zip(files, saved_files):
        dest_path = Path(temp_dir) / rel_path
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        await copy_upload(file, dest_path)

    update_db()
    if stream:
        return StreamingResponse(directory_progress(temp_dir, project, folder_name), media_type="application/x-ndjson")

    process_directory(temp_dir, project_id=project, folder_name=folder_name)
    return {
        "files_count": len(saved_files),
        "project_id": project,
        "files": saved_files,
        "status": "processed"
    }


@app.post("/process-directory")
async def process_local_directory(body: DirectoryPath):
    if not os.path.isdir(body.path):
        raise HTTPException(status_code=400, detail=f"Directory not found: {body.path}")
    
    folder = Path(body.path).resolve()
    if not is_trusted(folder):
        raise HTTPException(403, "This server directory is not trusted.")
    
    update_db()
    project = str(body.project_id or uuid5(NAMESPACE_URL, Path(body.path).resolve().as_uri()))
    process_directory(folder, project_id=project, folder_name=folder.name)

    return {
        "directory": body.path,
        "project_id": project,
        "status": "processed"
    }
    


@app.get("/providers")
def providers():
    return {"providers": get_providers()}


@app.get("/providers/{provider}/models")
def get_provider_models(provider: str):
    if provider not in get_providers():
        raise HTTPException(status_code=404, detail="Unknown provider.")
    requires_api_key = provider != "ollama" and not get_provider_api_key(provider)
    return {
        "provider": provider,
        "requires_api_key": requires_api_key,
        "models": [] if requires_api_key else get_chat_models(provider),
    }


@app.post("/providers/{provider}/api-key")
def save_api_key(provider: str, data: ProviderRequest, request: Request):
    origin = request.headers.get("origin")
    if origin is not None and origin not in origins:
        raise HTTPException(status_code=403, detail="This origin cannot save API keys.")
    if provider not in get_providers():
        raise HTTPException(status_code=404, detail="Unknown provider.")
    try:
        save_provider_api_key(provider, data.api_key.get_secret_value().strip())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Could not save the API key.") from exc
    return get_provider_models(provider)


@app.post("/response")
async def receive_selection(selection: CodeSelection):
    try:
        explanation = await explain_code_async(
            selection.code, model=selection.model,
            project_id=str(selection.project_id) if selection.project_id else None,
            source_path=relative_source_path(selection.source_path) if selection.source_path else None,
            start_line=selection.startLine, end_line=selection.endLine,
        )
        return {"explanation": explanation}
    except LLMConfigError as e:
        raise HTTPException(status_code=500, detail=f"LLM configuration error: {e}")
    except LLMProviderError as e:
        raise HTTPException(status_code=502, detail=f"LLM provider error: {e}")
    except LLMError as e:
        raise HTTPException(status_code=500, detail=f"LLM error: {e}")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
