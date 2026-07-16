import os
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()
api_key = os.environ.get("GEMINI_API")
if api_key:
    api_key = api_key.strip("'\" ")
print("API Key loaded (first 5 chars):", api_key[:5] if api_key else "None")
print("API Key total length:", len(api_key) if api_key else 0)

try:
    genai.configure(api_key=api_key)
    models = genai.list_models()
    print("Successfully connected! Available models:")
    for m in list(models)[:5]:
        print(f"  - {m.name}")
except Exception as e:
    print("Failed to query Gemini API:")
    print(e)
