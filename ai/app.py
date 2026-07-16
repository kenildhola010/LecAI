# pyrefly: ignore [missing-import]
from fastapi import FastAPI, UploadFile, File, HTTPException
# pyrefly: ignore [missing-import]
from fastapi.staticfiles import StaticFiles
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware
# pyrefly: ignore [missing-import]
from pydantic import BaseModel
from services.file_service import save_file
from services.transcription_service import transcribe_audio
from services.chunking_service import create_chunks
from services.embedding_service import get_embedding
from services.vector_db_service import store_chunks
from services.storage_service import save_transcript
from services.lecture_db import create_lecture, get_lecture, list_lectures
from services.retrieval_service import search_chunks
from services.llm_service import generate_answer, generate_lecture_summary, classify_query, generate_global_answer
import uuid
import json
import os

app = FastAPI()

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"message": "AI Service Running"}


@app.post("/upload-audio")
def upload_audio(audio: UploadFile = File(...)):
    # 1. Save local file
    path = save_file(audio)
    
    # 2. Transcribe and extract metadata
    try:
        segments, info = transcribe_audio(path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
    
    lecture_id = str(uuid.uuid4())
    title = os.path.splitext(audio.filename)[0].replace("_", " ").title()

    # 3. Save full transcript separately
    save_transcript(lecture_id, segments)

    # NEW: Generate structured summary using segments!
    summary_json = None
    try:
        summary_dict = generate_lecture_summary(segments)
        summary_json = json.dumps(summary_dict)
    except Exception as e:
        print(f"Failed to generate summary: {e}")

    # 4. Save metadata to SQLite
    metadata = create_lecture(
        lecture_id=lecture_id,
        title=title,
        duration=info["duration"],
        language=info["language"],
        source_file=audio.filename,
        summary=summary_json
    )

    # 5. Chunking with index
    chunks = create_chunks(segments)

    # 6. Generate embeddings
    embeddings = [get_embedding(chunk["text"]) for chunk in chunks]

    # 7. Batch store in ChromaDB
    store_chunks(
        chunks=chunks,
        embeddings=embeddings,
        lecture_id=lecture_id,
        source_file=audio.filename
    )

    return {
        "message": "Upload & Processing Successful",
        "lecture_id": lecture_id,
        "metadata": metadata
    }


@app.get("/lectures")
def get_all_lectures():
    return list_lectures()


@app.get("/lectures/{lecture_id}")
def get_lecture_details(lecture_id: str):
    metadata = get_lecture(lecture_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="Lecture not found")
    
    transcript_path = f"data/{lecture_id}.json"
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            transcript = json.load(f)
    except FileNotFoundError:
        transcript = []

    return {
        "metadata": metadata,
        "transcript": transcript
    }


class QueryRequest(BaseModel):
    lecture_id: str
    query: str
    top_k: int = 4


@app.post("/query")
def query_lecture(request: QueryRequest):
    # 1. Fetch metadata first to make sure lecture exists
    metadata = get_lecture(request.lecture_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="Lecture not found")

    # 2. Classify the query as GLOBAL or LOCAL
    q_type = classify_query(request.query)

    if q_type == "GLOBAL":
        # Load the full transcript from data/{lecture_id}.json
        transcript_path = f"data/{request.lecture_id}.json"
        full_text = ""
        try:
            with open(transcript_path, "r", encoding="utf-8") as f:
                transcript_segments = json.load(f)
            full_text = " ".join([s["text"] for s in transcript_segments])
        except FileNotFoundError:
            pass
            
        answer = generate_global_answer(
            query=request.query,
            full_transcript=full_text,
            summary_data=metadata.get("summary")
        )
        return {
            "answer": answer,
            "sources": []
        }

    # 3. LOCAL Query Path (Standard RAG)
    query_embedding = get_embedding(request.query)
    chunks = search_chunks(
        query_embedding=query_embedding,
        lecture_id=request.lecture_id,
        top_k=request.top_k
    )

    if not chunks:
        return {
            "answer": "No relevant context found in this lecture to answer the query.",
            "sources": []
        }

    answer = generate_answer(request.query, chunks)
    return {
        "answer": answer,
        "sources": chunks
    }


@app.post("/lectures/{lecture_id}/summarize")
def summarize_existing_lecture(lecture_id: str):
    import sqlite3
    metadata = get_lecture(lecture_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="Lecture not found")
        
    transcript_path = f"data/{lecture_id}.json"
    if not os.path.exists(transcript_path):
        raise HTTPException(status_code=404, detail="Transcript file not found")
        
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            segments = json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load transcript: {str(e)}")
        
    # Generate summary
    try:
        summary_dict = generate_lecture_summary(segments)
        summary_json = json.dumps(summary_dict)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate summary: {str(e)}")
        
    # Update SQLite database
    conn = sqlite3.connect("data/lectures.db")
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE lectures
        SET summary = ?
        WHERE lecture_id = ?
    """, (summary_json, lecture_id))
    conn.commit()
    conn.close()
    
    # Reload metadata
    updated_metadata = get_lecture(lecture_id)
    return updated_metadata