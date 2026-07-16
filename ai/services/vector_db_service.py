# pyrefly: ignore [missing-import]
import chromadb
import uuid

client = chromadb.PersistentClient(
    path="chroma_db"
)

collection = client.get_or_create_collection(
    name="lectures_v3"
)


def store_chunks(
    chunks,
    embeddings,
    lecture_id,
    source_file
):
    if not chunks:
        return

    ids = [str(uuid.uuid4()) for _ in chunks]
    documents = [chunk["text"] for chunk in chunks]
    metadatas = [
        {
            "lecture_id": lecture_id,
            "source_file": source_file,
            "chunk_index": chunk["chunk_index"],
            "start": chunk["start"],
            "end": chunk["end"]
        }
        for chunk in chunks
    ]

    collection.add(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas
    )