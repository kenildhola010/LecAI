from services.embedding_service import get_embedding

vector = get_embedding(
    "Python is a programming language"
)

print("Dimensions:", len(vector))
print(vector[:10])