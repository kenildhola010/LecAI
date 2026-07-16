from services.embedding_service import get_embedding
from services.retrieval_service import search_chunks

query = "How should I start a paragraph?"

query_embedding = get_embedding(query)

results = search_chunks(query_embedding)

for i, result in enumerate(results):

    print(f"\nResult {i+1}")

    print(
        f"Time: {result['start']:.2f}s -> {result['end']:.2f}s | Chunk Index: {result.get('chunk_index')}"
    )

    print(result["text"])

    print("-" * 60)