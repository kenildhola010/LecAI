# pyrefly: ignore [missing-import]
from fastapi.testclient import TestClient
from app import app
import os

client = TestClient(app)

file_path = "uploads/Write it Right_Tricks of the Trade edited v2.mp3"

if not os.path.exists(file_path):
    print(f"Error: File not found at {file_path}")
    exit(1)

print(f"Testing upload of '{file_path}' to FastAPI...")
print("This may take 1-2 minutes as the Whisper model transcribes the audio...")

with open(file_path, "rb") as f:
    response = client.post(
        "/upload-audio",
        files={"audio": (os.path.basename(file_path), f, "audio/mpeg")}
    )

print("\n--- TEST RESULT ---")
print("Response status code:", response.status_code)
if response.status_code == 200:
    data = response.json()
    print("Success! Response JSON:")
    print(f"Message: {data.get('message')}")
    print(f"Lecture ID: {data.get('lecture_id')}")
    print(f"Metadata Saved: {data.get('metadata')}")
    
    # Let's verify SQLite was populated
    print("\nVerifying SQLite databases & data files...")
    from services.lecture_db import list_lectures
    lectures = list_lectures()
    print("Lectures in SQLite DB:", len(lectures))
    for lec in lectures:
        print(f"  - {lec['lecture_id']}: {lec['title']} ({lec['duration']:.2f}s, {lec['language']})")
        
    transcript_path = f"data/{data.get('lecture_id')}.json"
    if os.path.exists(transcript_path):
        print(f"Transcript JSON persisted successfully at: {transcript_path}")
    else:
        print(f"Error: Transcript JSON not found at {transcript_path}")
else:
    print("Failed! Response content:")
    print(response.text)
