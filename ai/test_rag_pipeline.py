# pyrefly: ignore [missing-import]
from fastapi.testclient import TestClient
from app import app
from services.lecture_db import list_lectures

client = TestClient(app)

# 1. Fetch available lectures from SQLite
lectures = list_lectures()

if not lectures:
    print("Error: No lectures found in SQLite database. Please run test_upload_endpoint.py first.")
    exit(1)

# Pick the first processed lecture
lecture = lectures[0]
lecture_id = lecture["lecture_id"]
title = lecture["title"]

print(f"Testing RAG query against lecture: '{title}' (ID: {lecture_id})")

# 2. Formulate query
query = "How should I start a paragraph according to the presenter?"
payload = {
    "lecture_id": lecture_id,
    "query": query,
    "top_k": 3
}

print(f"Sending Query: '{query}'...")
print("Calling /query endpoint (invoking Gemini API)...")

response = client.post("/query", json=payload)

print("\n--- RAG PIPELINE RESULT ---")
print("Status Code:", response.status_code)
if response.status_code == 200:
    data = response.json()
    print("\n[Gemini Answer]:")
    print(data.get("answer"))
    
    print("\n[Sources Retrieved]:")
    for i, src in enumerate(data.get("sources", [])):
        print(f"  Source {i+1} | Chunk Index: {src.get('chunk_index')} | Time: {src.get('start'):.2f}s -> {src.get('end'):.2f}s")
        print(f"  Text: \"{src.get('text')}\"\n")
else:
    print("Failed to get response!")
    print(response.text)
