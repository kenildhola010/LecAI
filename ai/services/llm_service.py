# pyrefly: ignore [missing-import]
import os
import google.generativeai as genai
from dotenv import load_dotenv



def format_timestamp(seconds):
    """Converts seconds float into MM:SS string representation."""
    minutes = int(seconds // 60)
    remaining_secs = int(seconds % 60)
    return f"{minutes:02d}:{remaining_secs:02d}"


def generate_answer(query, context_chunks):
    """Generates an answer to the query grounded strictly in the retrieved context chunks,

    citing precise timestamps.
    """
    # Dynamic reload of .env file (helps if the user updates API keys on the fly)
    load_dotenv(override=True)
    current_key = os.environ.get("GEMINI_API") or os.environ.get("GEMINI_API_KEY")
    if current_key:
        current_key = current_key.strip("'\" ")
        genai.configure(api_key=current_key)

    if not current_key:
        return "Error: Gemini API Key is missing or not configured."

    # Format the context blocks with timestamps and chunk indexes
    context_blocks = []
    for chunk in context_chunks:
        start_ts = format_timestamp(chunk["start"])
        end_ts = format_timestamp(chunk["end"])
        timestamp_label = f"[{start_ts} - {end_ts}]"
        
        context_blocks.append(
            f"Source Timestamp {timestamp_label} (Chunk Index {chunk.get('chunk_index', 0)}):\n"
            f"\"{chunk['text']}\""
        )

    context_text = "\n\n".join(context_blocks)

    system_prompt = (
        "You are an expert AI Lecture Assistant. Your job is to answer the user's question based strictly and ONLY on the provided lecture transcript segments. "
        "Do not use external knowledge or assume facts not explicitly mentioned in the context.\n\n"
        "CRITICAL RULE FOR CITATIONS:\n"
        "For EVERY statement or claim you make in your answer, you MUST cite the source timestamp range in the format [MM:SS - MM:SS] at the end of the sentence or point. "
        "For example: 'The presenter suggests keeping verbs close to subjects [00:16 - 00:40].'\n\n"
        "If the context does not contain enough information to answer the question, state: 'I'm sorry, but this topic is not discussed in the provided lecture transcript.' and list the sources that were close but didn't contain the answer."
    )

    prompt = f"""
{system_prompt}

Lecture Context:
{context_text}

User Question: {query}
"""

    model = genai.GenerativeModel("gemini-2.5-flash")
    
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"Error communicating with Gemini: {str(e)}"


def generate_lecture_summary(transcript_segments) -> dict:
    """Generates a structured summary, takeaways, key topics, and outline for the lecture using the transcript segments.
    """
    load_dotenv(override=True)
    current_key = os.environ.get("GEMINI_API") or os.environ.get("GEMINI_API_KEY")
    if not current_key:
        return {
            "summary": "Summary not available: Gemini API Key missing.",
            "key_takeaways": [],
            "key_topics": [],
            "outline": []
        }
    genai.configure(api_key=current_key.strip("'\" "))
    
    # Format segments for the prompt
    formatted_segments = []
    for s in transcript_segments:
        formatted_segments.append(f"[{format_timestamp(s['start'])}] {s['text']}")
    full_transcript_text = "\n".join(formatted_segments)
    
    prompt = f"""
You are a lecture analysis expert. Analyze the following lecture transcript with timestamps and generate a structured summary, key takeaways, key topics/tags, and a chronological outline of the sections.

Lecture Transcript:
{full_transcript_text}

You must return a JSON object with the following exact keys and structure:
{{
  "summary": "A concise paragraph summarizing the main purpose and content of this lecture.",
  "key_takeaways": [
    "Key takeaway point 1",
    "Key takeaway point 2",
    ...
  ],
  "key_topics": [
    "topic1",
    "topic2",
    ...
  ],
  "outline": [
    {{
      "title": "Introduction / Section Title",
      "start": 0.0,
      "end": 60.0,
      "description": "Brief description of what is covered in this section."
    }},
    ...
  ]
}}

Make sure the output is valid JSON, containing only the JSON object. Do not include markdown formatting or backticks.
"""
    model = genai.GenerativeModel("gemini-2.5-flash")
    try:
        import json
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"Error generating lecture summary: {e}")
        # Return a fallback structure
        return {
            "summary": "Unable to generate summary due to an error.",
            "key_takeaways": ["Please check the transcript manually."],
            "key_topics": ["Error"],
            "outline": []
        }


def classify_query(query: str) -> str:
    """Classifies a user query as either 'GLOBAL' (general summary, overview, main topics, 
    takeaways, entire lecture scope) or 'LOCAL' (specific facts, details, numbers, or specific sections).
    """
    # Quick keyword check to avoid API call if obvious
    lower_query = query.lower()
    global_keywords = ["summary", "summarize", "overview", "what is this lecture about", "what is the lecture about", "main takeaways", "key points", "main topics", "what did we discuss", "general theme", "structure of the lecture", "give me a summary"]
    if any(kw in lower_query for kw in global_keywords):
        return "GLOBAL"
        
    # Otherwise use Gemini for accurate classification
    load_dotenv(override=True)
    current_key = os.environ.get("GEMINI_API") or os.environ.get("GEMINI_API_KEY")
    if not current_key:
        return "LOCAL"  # Fallback
        
    genai.configure(api_key=current_key.strip("'\" "))
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    prompt = (
        "Classify the following user query about a lecture as either 'GLOBAL' or 'LOCAL'.\n"
        "- GLOBAL: The query asks about the lecture as a whole, its summary, main themes, structure, outline, overall topics, or key takeaways.\n"
        "- LOCAL: The query asks about a specific detail, fact, question, definition, math problem, or specific segment mentioned in the lecture.\n\n"
        f"Query: \"{query}\"\n\n"
        "Respond with exactly one word: either GLOBAL or LOCAL."
    )
    try:
        response = model.generate_content(prompt)
        res_text = response.text.strip().upper()
        if "GLOBAL" in res_text:
            return "GLOBAL"
        return "LOCAL"
    except Exception:
        return "LOCAL"


def generate_global_answer(query: str, full_transcript: str, summary_data: dict = None) -> str:
    """Generates an answer to a global query based on the full transcript and/or pre-computed summary."""
    load_dotenv(override=True)
    current_key = os.environ.get("GEMINI_API") or os.environ.get("GEMINI_API_KEY")
    if not current_key:
        return "Error: Gemini API Key is missing or not configured."
    genai.configure(api_key=current_key.strip("'\" "))
    
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    summary_text = ""
    if summary_data:
        try:
            import json
            summary_text = json.dumps(summary_data, indent=2)
        except Exception:
            summary_text = str(summary_data)

    prompt = f"""
You are an expert AI Lecture Assistant. The user is asking a general/global question about the lecture.
You have access to the pre-computed summary of the lecture and the full transcript text.

Pre-computed Lecture Summary:
{summary_text}

Full Transcript:
{full_transcript}

User Question: {query}

Generate a clear, well-structured answer to the user's question. If you mention specific parts, try to reference the general time they occurred (e.g. "near the beginning", "in the middle", "around 12:30"). Since this is a global overview, you don't need to cite every single chunk, but keep it highly informative and answer thoroughly.
"""
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"Error communicating with Gemini: {str(e)}"

