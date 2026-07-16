import { useState, useEffect, useRef } from 'react';
import './App.css';

const API_BASE = "http://localhost:8000";

function App() {
  // Lecture lists & selection
  const [lectures, setLectures] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [activeLecture, setActiveLecture] = useState(null);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  // Chat panel state
  const [question, setQuestion] = useState("");
  const [chatHistories, setChatHistories] = useState({});
  const [chatLoading, setChatLoading] = useState(false);

  // File Upload State
  const [isDragging, setIsDragging] = useState(false);
  const [fileToUpload, setFileToUpload] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadStep, setUploadStep] = useState(0); // 0: Idle, 1: Uploading, 2: Transcribing, 3: Indexing

  // Audio Playback State
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [playbackSpeed, setPlaybackSpeed] = useState(1.0);
  const [activeSegmentIndex, setActiveSegmentIndex] = useState(-1);
  const [activeTab, setActiveTab] = useState("transcript"); // "transcript" or "insights"
  const [summarizing, setSummarizing] = useState(false);

  const audioRef = useRef(null);
  const fileInputRef = useRef(null);
  const chatEndRef = useRef(null);
  const stepIntervalRef = useRef(null);

  // Fetch all lectures on mount
  useEffect(() => {
    fetchLectures();
  }, []);

  // Sync scroll chat history to bottom
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistories, selectedId, chatLoading]);

  // Handle active transcript segment highlight based on current audio time
  useEffect(() => {
    if (!activeLecture || !activeLecture.transcript) return;
    
    const index = activeLecture.transcript.findIndex(
      (seg) => currentTime >= seg.start && currentTime <= seg.end
    );
    
    if (index !== activeSegmentIndex) {
      setActiveSegmentIndex(index);
    }
  }, [currentTime, activeLecture]);

  const fetchLectures = async () => {
    try {
      const res = await fetch(`${API_BASE}/lectures`);
      const data = await res.json();
      setLectures(data);
    } catch (err) {
      console.error("Error fetching lectures:", err);
    }
  };

  const selectLecture = async (id) => {
    setLoading(true);
    setIsPlaying(false);
    setCurrentTime(0);
    setActiveSegmentIndex(-1);
    setActiveTab("transcript");
    
    try {
      const res = await fetch(`${API_BASE}/lectures/${id}`);
      if (res.ok) {
        const data = await res.json();
        setActiveLecture(data);
        setSelectedId(id);
      }
    } catch (err) {
      console.error("Error loading lecture details:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateSummary = async () => {
    if (!selectedId || summarizing) return;
    setSummarizing(true);
    try {
      const res = await fetch(`${API_BASE}/lectures/${selectedId}/summarize`, {
        method: "POST",
      });
      if (res.ok) {
        const updatedMetadata = await res.json();
        setActiveLecture((prev) => ({
          ...prev,
          metadata: updatedMetadata,
        }));
        setLectures((prev) =>
          prev.map((lec) =>
            lec.lecture_id === selectedId
              ? { ...lec, summary: updatedMetadata.summary }
              : lec
          )
        );
        setActiveTab("insights");
      } else {
        alert("Failed to generate summary. Please ensure the API is working.");
      }
    } catch (err) {
      console.error("Error generating summary:", err);
      alert("Error generating summary: " + err.message);
    } finally {
      setSummarizing(false);
    }
  };

  // Drag and drop handlers
  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setFileToUpload(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFileToUpload(e.target.files[0]);
    }
  };

  // Upload and process file
  const handleUploadSubmit = async () => {
    if (!fileToUpload) return;
    
    setUploading(true);
    setUploadStep(1); // 1: Uploading

    // Step progression animation (since it runs synchronously on the server)
    let currentStep = 1;
    stepIntervalRef.current = setInterval(() => {
      if (currentStep === 1) {
        setUploadStep(2); // 2: Transcribing (takes longer)
        currentStep = 2;
      } else if (currentStep === 2) {
        // Keep in transcribing state for a bit, then move to indexing
        setUploadStep(3); // 3: Vector Indexing
        currentStep = 3;
      }
    }, 12000); // Progress estimate

    const formData = new FormData();
    formData.append("audio", fileToUpload);

    try {
      const res = await fetch(`${API_BASE}/upload-audio`, {
        method: "POST",
        body: formData,
      });

      if (res.ok) {
        const data = await res.json();
        clearInterval(stepIntervalRef.current);
        setUploadStep(4); // 4: Completed
        
        setTimeout(() => {
          setUploading(false);
          setFileToUpload(null);
          setUploadStep(0);
          fetchLectures();
          selectLecture(data.lecture_id);
        }, 1500);
      } else {
        alert("Upload failed. Make sure it is a valid audio file.");
        clearInterval(stepIntervalRef.current);
        setUploading(false);
      }
    } catch (err) {
      console.error("Error uploading audio:", err);
      clearInterval(stepIntervalRef.current);
      setUploading(false);
    }
  };

  // Submit query for RAG
  const handleQuerySubmit = async (e) => {
    e.preventDefault();
    if (!question.trim() || !selectedId || chatLoading) return;

    const userMsg = {
      sender: "user",
      text: question.trim(),
      timestamp: new Date(),
    };

    // Append to chat history
    setChatHistories((prev) => ({
      ...prev,
      [selectedId]: [...(prev[selectedId] || []), userMsg],
    }));
    
    setQuestion("");
    setChatLoading(true);

    try {
      const res = await fetch(`${API_BASE}/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          lecture_id: selectedId,
          query: userMsg.text,
          top_k: 4,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        const aiMsg = {
          sender: "ai",
          text: data.answer,
          sources: data.sources,
          timestamp: new Date(),
        };

        setChatHistories((prev) => ({
          ...prev,
          [selectedId]: [...(prev[selectedId] || []), aiMsg],
        }));
      } else {
        const errorData = await res.json();
        const errorMsg = {
          sender: "ai",
          text: `Error: ${errorData.detail || "Unable to get answer."}`,
          timestamp: new Date(),
        };
        setChatHistories((prev) => ({
          ...prev,
          [selectedId]: [...(prev[selectedId] || []), errorMsg],
        }));
      }
    } catch (err) {
      console.error("Error querying RAG:", err);
    } finally {
      setChatLoading(false);
    }
  };

  // Audio seek helper
  const seekTo = (seconds) => {
    if (audioRef.current) {
      audioRef.current.currentTime = seconds;
      setCurrentTime(seconds);
      if (!isPlaying) {
        audioRef.current.play();
        setIsPlaying(true);
      }
    }
  };

  // Play/Pause toggler
  const togglePlay = () => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
      } else {
        audioRef.current.play();
      }
      setIsPlaying(!isPlaying);
    }
  };

  // Playback rate handler
  const handleSpeedChange = (speed) => {
    setPlaybackSpeed(speed);
    if (audioRef.current) {
      audioRef.current.playbackRate = speed;
    }
  };

  // Format MM:SS helper
  const formatTime = (secs) => {
    const m = Math.floor(secs / 60);
    const s = Math.floor(secs % 60);
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  // Parse [MM:SS - MM:SS] formatted string from Gemini response into clickable elements
  const parseAnswerText = (text) => {
    if (!text) return "";
    
    const regex = /\[(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\]/g;
    const parts = [];
    let lastIndex = 0;
    let match;
    
    while ((match = regex.exec(text)) !== null) {
      const startIndex = match.index;
      
      if (startIndex > lastIndex) {
        parts.push(text.substring(lastIndex, startIndex));
      }
      
      const startMin = parseInt(match[1], 10);
      const startSec = parseInt(match[2], 10);
      const startTotalSeconds = startMin * 60 + startSec;
      
      const displayVal = match[0];
      
      parts.push(
        <span 
          key={startIndex} 
          className="citation-tag" 
          onClick={() => seekTo(startTotalSeconds)}
          title={`Seek player to ${displayVal}`}
        >
          {displayVal}
        </span>
      );
      
      lastIndex = regex.lastIndex;
    }
    
    if (lastIndex < text.length) {
      parts.push(text.substring(lastIndex));
    }
    
    return parts.length > 0 ? parts : text;
  };

  // Filter lectures listed in sidebar based on query
  const filteredLectures = lectures.filter((lec) =>
    lec.title.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const currentChat = chatHistories[selectedId] || [];

  return (
    <div className="app-container">
      {/* SIDEBAR DASHBOARD */}
      <div className="sidebar">
        <div className="sidebar-header">
          <div className="logo-area">
            <div className="logo-icon">L</div>
            <div className="logo-text">LecAI Assistant</div>
          </div>
        </div>

        <button 
          className="new-lecture-btn" 
          onClick={() => {
            setSelectedId(null);
            setActiveLecture(null);
            setFileToUpload(null);
          }}
        >
          <span>+</span> Upload Lecture
        </button>

        <div className="sidebar-search">
          <div className="search-input-wrapper">
            <input 
              type="text" 
              className="search-input" 
              placeholder="Search lectures..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            <span className="search-icon">🔍</span>
          </div>
        </div>

        <div className="lecture-list-container">
          <div className="lecture-list-title">My Lectures</div>
          {filteredLectures.map((lec) => (
            <button 
              key={lec.lecture_id} 
              className={`lecture-item ${lec.lecture_id === selectedId ? 'active' : ''}`}
              onClick={() => selectLecture(lec.lecture_id)}
            >
              <div className="lecture-item-title">{lec.title}</div>
              <div className="lecture-item-meta">
                <span className="meta-badge">{lec.language}</span>
                <span className="meta-badge">{formatTime(lec.duration)}</span>
              </div>
            </button>
          ))}
          {filteredLectures.length === 0 && (
            <div style={{ padding: '20px 8px', fontSize: '13px', color: 'var(--text-muted)' }}>
              No lectures indexed yet.
            </div>
          )}
        </div>
      </div>

      {/* MAIN CONTENT WORKSPACE */}
      <div className="main-content">
        <div className="main-header">
          <div className="selected-lecture-info">
            {activeLecture ? (
              <>
                <h2>{activeLecture.metadata.title}</h2>
                <p>Source file: {activeLecture.metadata.source_file}</p>
              </>
            ) : (
              <>
                <h2>LecAI Assistant Workspace</h2>
                <p>Upload a new lecture or select one from the sidebar</p>
              </>
            )}
          </div>
        </div>

        {/* WORKSPACE AREA */}
        {!selectedId ? (
          /* EMPTY STATE / FILE UPLOAD CONTAINER */
          <div className="empty-state">
            <div className="upload-card">
              {!uploading ? (
                <>
                  <div 
                    className={`drag-drop-zone ${isDragging ? 'dragging' : ''}`}
                    onDragOver={handleDragOver}
                    onDragLeave={handleDragLeave}
                    onDrop={handleDrop}
                    onClick={() => fileInputRef.current.click()}
                  >
                    <div className="upload-icon-wrapper">
                      <span>📁</span>
                    </div>
                    <div className="upload-title">Drag and drop audio file here</div>
                    <div className="upload-subtitle">Supports MP3, WAV, M4A (Max 25MB)</div>
                    <button className="browse-btn">Browse files</button>
                    <input 
                      type="file" 
                      ref={fileInputRef} 
                      onChange={handleFileChange} 
                      style={{ display: 'none' }}
                      accept="audio/*"
                    />
                  </div>

                  {fileToUpload && (
                    <div className="file-info">
                      <span className="file-name">📎 {fileToUpload.name}</span>
                      <button className="cancel-upload" onClick={() => setFileToUpload(null)}>✕</button>
                    </div>
                  )}

                  <button 
                    className="new-lecture-btn" 
                    style={{ width: '100%', padding: '14px', borderRadius: '10px' }}
                    onClick={handleUploadSubmit}
                    disabled={!fileToUpload}
                  >
                    Process Lecture
                  </button>
                </>
              ) : (
                /* PIPELINE LOADING GRAPHIC */
                <div className="processing-container">
                  <div className="processing-heading pulse">Processing Lecture Audio...</div>
                  <div className="progress-steps">
                    <div className={`progress-step ${uploadStep >= 1 ? (uploadStep > 1 ? 'completed' : 'active') : ''}`}>
                      <div className="step-indicator">{uploadStep > 1 ? "✓" : "1"}</div>
                      <span>Uploading audio file to server...</span>
                    </div>
                    <div className={`progress-step ${uploadStep >= 2 ? (uploadStep > 2 ? 'completed' : 'active') : ''}`}>
                      <div className="step-indicator">{uploadStep > 2 ? "✓" : "2"}</div>
                      <span>Transcribing audio & timestamps (Whisper)...</span>
                    </div>
                    <div className={`progress-step ${uploadStep >= 3 ? (uploadStep > 3 ? 'completed' : 'active') : ''}`}>
                      <div className="step-indicator">{uploadStep > 3 ? "✓" : "3"}</div>
                      <span>Building semantic chunks & vector storage (ChromaDB)...</span>
                    </div>
                    <div className={`progress-step ${uploadStep >= 4 ? 'completed' : ''}`}>
                      <div className="step-indicator">{uploadStep >= 4 ? "✓" : "4"}</div>
                      <span>Lecture parsed successfully!</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        ) : loading ? (
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <span className="pulse">Loading Lecture Content...</span>
          </div>
        ) : (
          /* ACTIVE LECTURE WORKSPACE PANEL */
          <div className="lecture-workspace">
            {/* AUDIO & CHRONOLOGICAL TRANSCRIPT TABS */}
            <div className="transcript-pane">
              <div className="workspace-tabs">
                <button 
                  className={`tab-btn ${activeTab === 'transcript' ? 'active' : ''}`}
                  onClick={() => setActiveTab('transcript')}
                >
                  📝 Transcript
                </button>
                <button 
                  className={`tab-btn ${activeTab === 'insights' ? 'active' : ''}`}
                  onClick={() => setActiveTab('insights')}
                >
                  ✨ AI Insights & Chapters
                </button>
              </div>

              {activeTab === 'transcript' ? (
                <div className="transcript-list">
                  {activeLecture?.transcript.map((seg, idx) => (
                    <div 
                      key={idx} 
                      className={`transcript-segment ${idx === activeSegmentIndex ? 'playing' : ''}`}
                      onClick={() => seekTo(seg.start)}
                    >
                      <div className="segment-time">{formatTime(seg.start)}</div>
                      <div className="segment-content">
                        <div className="segment-text">{seg.text}</div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="insights-container">
                  {activeLecture.metadata.summary ? (
                    <div className="insights-content">
                      
                      {/* 1. Summary paragraph */}
                      <div className="insights-card summary-card">
                        <h4 className="insights-section-title">Lecture Summary</h4>
                        <p className="summary-paragraph">
                          {activeLecture.metadata.summary.summary}
                        </p>
                      </div>

                      {/* 2. Key Topics/Tags */}
                      {activeLecture.metadata.summary.key_topics && activeLecture.metadata.summary.key_topics.length > 0 && (
                        <div className="insights-card topics-card">
                          <h4 className="insights-section-title">Key Topics</h4>
                          <div className="topics-tags-list">
                            {activeLecture.metadata.summary.key_topics.map((topic, i) => (
                              <span key={i} className="topic-tag-badge">
                                #{topic}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* 3. Key Takeaways Checklist */}
                      {activeLecture.metadata.summary.key_takeaways && activeLecture.metadata.summary.key_takeaways.length > 0 && (
                        <div className="insights-card takeaways-card">
                          <h4 className="insights-section-title">Key Takeaways</h4>
                          <ul className="takeaways-list">
                            {activeLecture.metadata.summary.key_takeaways.map((takeaway, i) => (
                              <li key={i} className="takeaway-item">
                                <span className="takeaway-bullet">✓</span>
                                <span className="takeaway-text">{takeaway}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* 4. Interactive Chapters / Outline */}
                      {activeLecture.metadata.summary.outline && activeLecture.metadata.summary.outline.length > 0 && (
                        <div className="insights-card outline-card">
                          <h4 className="insights-section-title">Interactive Chapters</h4>
                          <div className="timeline-outline">
                            {activeLecture.metadata.summary.outline.map((chapter, i) => {
                              const isCurrent = currentTime >= chapter.start && currentTime <= chapter.end;
                              return (
                                <div 
                                  key={i} 
                                  className={`timeline-chapter-item ${isCurrent ? 'current' : ''}`}
                                  onClick={() => seekTo(chapter.start)}
                                >
                                  <div className="timeline-dot-wrapper">
                                    <div className="timeline-dot"></div>
                                    <div className="timeline-line"></div>
                                  </div>
                                  <div className="chapter-details">
                                    <div className="chapter-header">
                                      <span className="chapter-time-badge">
                                        {formatTime(chapter.start)} - {formatTime(chapter.end)}
                                      </span>
                                      <h5 className="chapter-title">{chapter.title}</h5>
                                    </div>
                                    {chapter.description && (
                                      <p className="chapter-desc">{chapter.description}</p>
                                    )}
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="no-summary-fallback">
                      <div className="fallback-icon">✨</div>
                      <h3>No AI Insights Generated Yet</h3>
                      <p>Generate a structured summary, topics, and an interactive clickable outline for this lecture.</p>
                      <button 
                        className="generate-insights-btn"
                        onClick={handleGenerateSummary}
                        disabled={summarizing}
                      >
                        {summarizing ? (
                          <span className="pulse">Generating Insights (Takes ~10s)...</span>
                        ) : (
                          "Generate AI Insights"
                        )}
                      </button>
                    </div>
                  )}
                </div>
              )}

              {/* AUDIO PLAYER BAR */}
              <div className="custom-player-bar">
                <div className="player-controls">
                  <button className="play-pause-btn" onClick={togglePlay}>
                    {isPlaying ? "⏸" : "▶"}
                  </button>
                  <div className="time-display">
                    {formatTime(currentTime)} / {formatTime(duration || activeLecture.metadata.duration)}
                  </div>
                </div>

                <div className="progress-slider-wrapper">
                  <input 
                    type="range" 
                    className="progress-slider" 
                    min={0}
                    max={duration || activeLecture.metadata.duration}
                    value={currentTime}
                    onChange={(e) => seekTo(parseFloat(e.target.value))}
                  />
                </div>

                <select 
                  className="speed-control" 
                  value={playbackSpeed}
                  onChange={(e) => handleSpeedChange(parseFloat(e.target.value))}
                >
                  <option value={1.0}>1.0x Speed</option>
                  <option value={1.25}>1.25x Speed</option>
                  <option value={1.5}>1.5x Speed</option>
                  <option value={2.0}>2.0x Speed</option>
                </select>

                <audio 
                  ref={audioRef}
                  src={`${API_BASE}/uploads/${activeLecture.metadata.source_file}`}
                  onTimeUpdate={() => setCurrentTime(audioRef.current?.currentTime || 0)}
                  onLoadedMetadata={() => setDuration(audioRef.current?.duration || 0)}
                  onPlay={() => setIsPlaying(true)}
                  onPause={() => setIsPlaying(false)}
                />
              </div>
            </div>

            {/* AI ASSISTANT CHAT PANELS */}
            <div className="chat-pane">
              <div className="chat-pane-header">
                <div className="chat-pane-title">💬 AI Study Buddy</div>
                <div className="chat-pane-desc">Ask questions grounded in the lecture audio</div>
              </div>

              <div className="chat-messages">
                {currentChat.map((msg, idx) => (
                  <div key={idx} className={`chat-message ${msg.sender}`}>
                    <div className="message-bubble">
                      {msg.sender === "ai" ? parseAnswerText(msg.text) : msg.text}
                    </div>
                    <span className="chat-message-time">{msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                  </div>
                ))}
                {chatLoading && (
                  <div className="chat-message ai">
                    <div className="message-bubble pulse" style={{ color: 'var(--text-muted)' }}>
                      Analyzing lecture sources and generating answer...
                    </div>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>

              <div className="chat-input-wrapper">
                <form className="chat-input-form" onSubmit={handleQuerySubmit}>
                  <textarea 
                    className="chat-textarea" 
                    placeholder="Ask a question about this lecture..."
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        handleQuerySubmit(e);
                      }
                    }}
                  />
                  <button 
                    type="submit" 
                    className="send-message-btn"
                    disabled={!question.trim() || chatLoading}
                  >
                    ➤
                  </button>
                </form>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
