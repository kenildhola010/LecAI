from services.transcription_service import transcribe_audio
from services.chunking_service import create_chunks

segments, info = transcribe_audio(
    "uploads/Write it Right_Tricks of the Trade edited v2.mp3"
)

chunks = create_chunks(
    segments,
    target_duration=30,
    overlap_duration=10
)

print("Total Chunks:", len(chunks))

for chunk in chunks[:3]:
    print("\n------------------")
    print("Start:", chunk["start"])
    print("End:", chunk["end"])
    print(chunk["text"])