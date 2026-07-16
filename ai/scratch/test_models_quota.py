import os
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv(override=True)
api_key = os.environ.get("GEMINI_API")
if api_key:
    api_key = api_key.strip("'\" ")
genai.configure(api_key=api_key)

models_to_test = ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-pro"]

for model_name in models_to_test:
    print(f"Testing model: {model_name}...")
    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content("Say 'hello test' in one word.")
        print(f"  SUCCESS! Response: {response.text.strip()}")
    except Exception as e:
        print(f"  FAILED: {str(e)[:200]}")
