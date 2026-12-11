from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List

import os
import tempfile
import shutil
import uvicorn

from Rag.db_setup import update_db
from Rag.embbed import process_file, process_directory
from llm import explain_code

class DirectoryPath(BaseModel):
    path: str

class CodeSelection(BaseModel):
    code: str

    startLine: int
    startColumn: int

    endLine: int
    endColumn: int

app = FastAPI()

origins = [
    "http://localhost:3000",
    "http://localhost:8000",
    "http://localhost:8000/upload",
    "http://localhost:8000/response",
    # Add more origins here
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

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    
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
            client
        )

        text = contents.decode("utf-8")

        return {
            "filename": file.filename,
            "code": text,
            "chunks_count": chunks_count
        }

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.post("/upload-directory")
async def upload_directory(files: List[UploadFile] = File(...)):
    update_db()

    with tempfile.TemporaryDirectory() as temp_dir:
        saved_files = []
        for file in files:
            rel_path = os.path.normpath(file.filename).lstrip("\\/")
            if rel_path.startswith(".."):
                raise HTTPException(status_code=400, detail=f"Invalid file path: {file.filename}")

            dest_path = os.path.join(temp_dir, rel_path)
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            contents = await file.read()
            with open(dest_path, "wb") as f:
                f.write(contents)
            saved_files.append(rel_path)

        process_directory(temp_dir)

    return {
        "files_count": len(saved_files),
        "files": saved_files,
        "status": "processed"
    }


@app.post("/process-directory")
async def process_local_directory(body: DirectoryPath):
    if not os.path.isdir(body.path):
        raise HTTPException(status_code=400, detail=f"Directory not found: {body.path}")

    update_db()
    process_directory(body.path)

    return {
        "directory": body.path,
        "status": "processed"
    }
    
    
@app.post("/response")
async def receive_selection(selection: CodeSelection):
    # Call the LLM function to explain the selected code
    explanation = explain_code(selection.code)
    return {"explanation": explanation}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)