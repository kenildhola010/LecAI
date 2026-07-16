from services.transcription_service import transcribe_audio
from services.chunking_service import create_chunks
from services.embedding_service import get_embedding
from services.vector_db_service import store_chunks

lecture_id = "write_it_right_001"

source_file = (
    "Write it Right_Tricks of the Trade edited v2.mp3"
)

# Step 1: Transcribe audio
segments, info = transcribe_audio(
    f"uploads/{source_file}"
)

print("Segments:", len(segments))

# Step 2: Create duration-based chunks
chunks = create_chunks(
    segments,
    target_duration=30,
    overlap_duration=10
)

print("Chunks:", len(chunks))

# Step 3: Generate embeddings
embeddings = []

for chunk in chunks:

    embeddings.append(
        get_embedding(
            chunk["text"]
        )
    )

# Step 4: Store in ChromaDB
store_chunks(
    chunks,
    embeddings,
    lecture_id,
    source_file
)

print("\nStored Successfully!")

# Step 5: Verify first few chunks
for i, chunk in enumerate(chunks[:3]):

    print(f"\nChunk {i+1}")

    print(
        f"Time: {chunk['start']:.2f}s -> {chunk['end']:.2f}s"
    )

    print(chunk["text"][:250])

    print("-" * 60)