# LecAI Assistant

An interactive, AI-powered learning platform designed for audio lectures. It automates the transcription, organization, and semantic indexing of spoken content to enable advanced study assistant features.

## Core Features

1. **Audio Transcription & Caching**: Converts uploaded audio into text segments with precise timestamps.
2. **Interactive Playback**: Synchronizes audio playback with the active transcript segment and lets users navigate by clicking segments.
3. **Structured AI Summaries & Chapters**: Generates high-level summaries, key topics/takeaways, and clickable chronological outlines (chapters) of the lecture.
4. **Hybrid Conversational RAG (Retrieval-Augmented Generation)**: Uses a semantic query classifier to dynamically route questions either to a **Local RAG Pipeline** (for specific detail extraction with timestamp citations) or a **Global RAG Pipeline** (for high-level, synthesis-oriented questions).
5. **Interactive Citations**: Renders timestamp citations in AI responses as clickable badges that seek the audio player to the exact moment the speaker discussed that topic.

---

## Technical Stack

* **Frontend**: React (Vite), Custom CSS3 variables, HTML5 Web Audio API.
* **Backend**: FastAPI (Python) for async REST endpoints.
* **Transcription Engine**: Whisper (`faster_whisper` implementation using the `"base"` model for low latency CPU/GPU inference).
* **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2` (384-dimensional dense vectors calculated locally).
* **Vector Database**: ChromaDB (`chromadb` PersistentClient) for local storage, metadata filtering, and cosine-similarity searches.
* **Relational Database**: SQLite3 for relational storage of lecture metadata and pre-computed summaries.
* **LLM Orchestrator**: Google Gemini API (`gemini-2.5-flash`) for query classification, structured summarization, and retrieval-grounded generation.

---

## System Architecture & Data Flow

### A. Ingestion & Preprocessing Pipeline
When a user uploads an audio lecture, the system performs a multi-step ETL (Extract, Transform, Load) pipeline:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant FE as Frontend Client
    participant API as FastAPI Router (app.py)
    participant WH as Whisper Service
    participant Gemini as Gemini LLM (gemini-2.5-flash)
    participant SQL as SQLite Metadata DB
    participant Vect as ChromaDB Vector DB

    User->>FE: Selects and uploads audio file
    FE->>API: POST /upload-audio (Multipart Form File)
    API->>API: Save raw audio file to uploads/
    API->>WH: Call transcribe_audio()
    WH-->>API: Returns segments (text, start, end) & audio info
    API->>API: Save full transcript JSON (data/{lecture_id}.json)
    API->>Gemini: Call generate_lecture_summary(segments)
    Gemini-->>API: Returns structured JSON (Summary, Key Topics, Takeaways, Chapters)
    API->>SQL: Save lecture metadata & summary details in SQLite (lectures table)
    API->>API: Call create_chunks(segments) (Target 30s, Overlap 10s)
    API->>API: Encode chunks via SentenceTransformer into embeddings
    API->>Vect: Bulk store document text, embeddings, & segment metadata in ChromaDB
    API-->>FE: Return processing confirmation (200 OK + lecture_id & metadata)
    FE->>User: Selects new lecture & displays playback view
```

1. **File Ingestion**: The audio file is written to the `uploads/` directory.
2. **Speech-to-Text**: `faster_whisper` transcribes the audio, emitting segment objects with start and end times.
3. **Structured Summary**: The backend formats segments chronologically and prompts the `gemini-2.5-flash` model, requesting a JSON response matching the schema (summary, takeaways, topics, chapters timeline).
4. **Relational Ingestion**: The metadata and summary are inserted into the SQLite database.
5. **Sliding-Window Chunking**: The transcript segments are compiled into semantic blocks grouped by duration (30-second target with 10-second overlap) to retain temporal boundaries.
6. **Vector Ingestion**: Chunks are embedded using `all-MiniLM-L6-v2` and pushed to ChromaDB.

---

### B. Live Playback & Interactive UI Highlight Flow
Once loaded, the frontend synchronizes user actions and audio timestamps:

```mermaid
graph TD
    A[Audio Player Playback] -->|onTimeUpdate event| B(Update currentTime state)
    B --> C{"Find segment where start <= currentTime <= end"}
    C -->|Segment Found| D[Set activeSegmentIndex state]
    C -->|No Match| E[Keep activeSegmentIndex unchanged]
    D -->|React Render| F[Highlight playing transcript block & auto-scroll]

    G[User clicks transcript segment OR chapter] -->|seekTo seconds| H[Update audio player currentTime]
    H -->|Play audio| A
```

* **Dynamic Highlight**: The UI listens to progress updates from the native `<audio>` element. When a timestamp threshold is passed, the matching segment is highlighted using a `.playing` CSS class definition.
* **Timeline Seeks**: Clicking on a segment or a chapter item updates the audio element's state, making navigating the recording intuitive.

---

### C. Hybrid Conversational RAG Architecture
When a user asks a question, the system dynamically shifts its querying logic depending on the user's intent:

```mermaid
flowchart TD
    A[User inputs search query] --> B[POST /query Endpoint]
    B --> C{Classify Query: GLOBAL or LOCAL?}
    
    C -->|GLOBAL| D[Global Retrieval Pipeline]
    D --> E[Retrieve pre-computed summary from SQLite]
    D --> F[Read entire raw transcript text from disk JSON]
    E --> G[Format Prompt: Summary + Full Transcript + Query]
    F --> G
    G --> H[Query gemini-2.5-flash with Global Context]
    H --> I[Return synthesis response with general timestamps]

    C -->|LOCAL| J[Local RAG Pipeline]
    J --> K[Embed user query using SentenceTransformers]
    K --> L[Vector similarity search in ChromaDB filtered by lecture_id]
    L --> M[Retrieve top_k context chunks with precise timestamps]
    M --> N[Format Prompt: Grounded Context Chunks + Citations Instructions]
    N --> O[Query gemini-2.5-flash with Local Context Constraints]
    O --> P[Return generated response with precise citation ranges]

    I --> Q[Frontend receives response]
    P --> Q
    Q --> R["Regex Parser replaces [MM:SS - MM:SS] text with Interactive Citation Badges"]
    R --> S[Clicking citation triggers seekTo start_seconds]
```

1. **Query Classification**: Checks for common global terms first, then uses Gemini to classify the query as either `GLOBAL` (about themes, summaries) or `LOCAL` (asking for details, specific definitions).
2. **Local RAG**: Generates the query embedding, retrieves top chunks from ChromaDB filtering by `lecture_id`, and feeds them to Gemini. Gemini must cite exact timestamp ranges `[MM:SS - MM:SS]`.
3. **Global RAG**: Retrieves pre-computed summaries and the full transcript to construct a high-level answering context for Gemini.
4. **Interactive Citations**: Client-side regex converts timestamp strings into clickable buttons that seek the player to the exact audio location.

---

## Folder Structure

```
e:/LecAI/
├── ai/                              # Backend Python Code
│   ├── app.py                       # FastAPI Application entry point (routing & endpoint declarations)
│   ├── requirements.txt             # Python packages listing
│   ├── uploads/                     # Storage folder for raw uploaded audio files (mounted statically)
│   ├── data/                        # Persistent Storage for SQLite database and raw transcript JSONs
│   │   ├── lectures.db              # SQLite Database containing lecture metadata and JSON summary representations
│   │   └── {lecture_id}.json        # Granular Whisper transcript segments for a specific lecture ID
│   ├── chroma_db/                   # Persistent ChromaDB vector databases
│   └── services/                    # Component-specific backend logic
│       ├── file_service.py          # Local audio file disk writer
│       ├── transcription_service.py # Faster-Whisper interface loader and segment transcriber
│       ├── chunking_service.py      # Durational segment chunker with sliding overlap parameters
│       ├── embedding_service.py     # Local SentenceTransformers embedding encoder
│       ├── vector_db_service.py     # ChromaDB ingestion pipeline (adds documents, metadata, and vectors)
│       ├── retrieval_service.py     # ChromaDB similarity querying with lecture-level filtering
│       ├── storage_service.py       # Segment transcript JSON reader/writer
│       ├── lecture_db.py            # SQLite helper queries (CRUD for lecture schemas)
│       └── llm_service.py           # Gemini interaction logic (answering, summarization, query classification)
└── frontend/                        # Frontend React Code
    ├── package.json                 # Node packages manifest
    ├── index.html                   # Entry point webpage container
    ├── src/
    │   ├── main.jsx                 # React DOM bootstrapper
    │   ├── App.jsx                  # Main interface application logic, state, and websocket/REST bindings
    │   └── App.css                  # UI theme guidelines, fonts, glassmorphism styles, and animations
    └── public/                      # Static assets
```

---

## Getting Started

### System Prerequisites & Models

#### 1. System Dependencies (FFmpeg)
The transcription service (`faster-whisper`) requires **FFmpeg** to decode and process audio files.
* **Windows**: Download from [ffmpeg.org](https://ffmpeg.org/), extract, and add the `bin` directory to your user/system environment **PATH** variable.
* **macOS**: Install via Homebrew: `brew install ffmpeg`
* **Linux**: Install via your package manager, e.g., `sudo apt install ffmpeg`

#### 2. AI Models Configuration
The application utilizes the following models:
* **Transcription Model (Local)**: Whisper **`base`** model (downloaded automatically on the first audio file upload, ~140 MB).
* **Embeddings Model (Local)**: **`all-MiniLM-L6-v2`** from SentenceTransformers (downloaded automatically on first ingestion/query, ~90 MB).
* **Reasoning Model (Cloud API)**: Google Gemini **`gemini-2.5-flash`** (requires a Gemini API key configured in your backend `.env` file).

### Backend Setup
1. Navigate to the `ai` directory:
   ```bash
   cd ai
   ```
2. Create a virtual environment and activate it:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   # Also ensure you have: faster-whisper sentence-transformers chromadb fastapi uvicorn pydantic
   ```
4. Set up environment variables:
   Create a `.env` file in the `ai` folder and add your Gemini API key:
   ```env
   GEMINI_API_KEY="your-gemini-api-key-here"
   ```
5. Run the FastAPI server:
   ```bash
   uvicorn app:app --reload
   ```

### Frontend Setup
1. Navigate to the `frontend` directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Run the development server:
   ```bash
   npm run dev
   ```
4. Open [http://localhost:5173](http://localhost:5173) in your browser.
