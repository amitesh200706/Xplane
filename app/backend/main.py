from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, SecretStr
from typing import List
from dotenv import load_dotenv

import os
import tempfile
from pathlib import Path, PureWindowsPath
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL
import uvicorn

from Rag.db_setup import update_db
from Rag.embbed import process_file, process_directory
from llm import explain_code_async, LLMConfigError, LLMError, LLMProviderError
from llm.config import LLMSettings
from llm.models import get_chat_models, get_provider_api_key, get_providers, save_provider_api_key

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
    model: str | None = None

class ProviderRequest(BaseModel):
    api_key: SecretStr

DEFAULT_MODEL_CHOICES = [
    "gemini/gemini-2.5-flash",
    "gemini/gemini-2.0-flash",
    "gpt-4o-mini",
    "gpt-4o",
    "anthropic/claude-sonnet-4-5",
    "ollama/llama3",
]

app = FastAPI()

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {"message": "Welcome traveler!"}

def relative_source_path(name):
    path = PureWindowsPath(name or "")
    if path.anchor or not path.parts or ".." in path.parts or any(":" in part for part in path.parts):
        raise HTTPException(status_code=400, detail="Expected a project-relative file path")
    return path.as_posix()


@app.post("/upload")
async def upload(file: UploadFile = File(...), project_id: UUID | None = Form(None),
                 source_path: str | None = Form(None)):
    project = str(project_id or uuid4())
    source_path = relative_source_path(source_path or file.filename)
    
    suffix = os.path.splitext(file.filename)[1]

    with tempfile.NamedTemporaryFile(
        delete=False,
        suffix=suffix
    ) as temp:

        contents = await file.read()
        temp.write(contents)

        temp_path = temp.name


    try:
        client = update_db()

        chunks_count = process_file(
            temp_path,
            client, project_id=project, source_path=source_path
        )

        text = contents.decode("utf-8")

        return {
            "filename": file.filename,
            "project_id": project,
            "source_path": source_path,
            "code": text,
            "chunks_count": chunks_count
        }

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.post("/upload-directory")
async def upload_directory(files: List[UploadFile] = File(...), project_id: UUID | None = Form(None)):
    project = str(project_id or uuid4())
    update_db()

    with tempfile.TemporaryDirectory() as temp_dir:
        saved_files = []
        for file in files:
            rel_path = relative_source_path(file.filename)

            dest_path = os.path.join(temp_dir, rel_path)
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            contents = await file.read()
            with open(dest_path, "wb") as f:
                f.write(contents)
            saved_files.append(rel_path)

        process_directory(temp_dir, project_id=project)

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

    update_db()
    project = str(body.project_id or uuid5(NAMESPACE_URL, Path(body.path).resolve().as_uri()))
    process_directory(body.path, project_id=project)

    return {
        "directory": body.path,
        "project_id": project,
        "status": "processed"
    }
    
    
@app.get("/models")
def list_models():
    settings = LLMSettings.from_env()
    models = list(dict.fromkeys([settings.model, *settings.fallback_models, *DEFAULT_MODEL_CHOICES]))
    return {"default_model": settings.model, "models": models}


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
    uvicorn.run(app, host="0.0.0.0", port=8000)
