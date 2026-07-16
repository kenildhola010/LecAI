# pyrefly: ignore [missing-import]
import chromadb

client = chromadb.PersistentClient(
    path="chroma_db"
)


def search_chunks(query_embedding, lecture_id=None, top_k=3):
    collection = client.get_or_create_collection(
        name="lectures_v3"
    )

    where_filter = {"lecture_id": lecture_id} if lecture_id else None

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where=where_filter
    )

    response = []

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    for doc, metadata in zip(
        documents,
        metadatas
    ):

        response.append(
            {
                "text": doc,
                "chunk_index": metadata.get("chunk_index", 0),
                "start": metadata["start"],
                "end": metadata["end"]
            }
        )

    return response