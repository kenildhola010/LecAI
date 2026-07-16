from services.transcription_service import transcribe_audio

segments, info = transcribe_audio(
    r"uploads\Write it Right_Tricks of the Trade edited v2.mp3"
)

print("Number of segments:", len(segments))

for segment in segments[:5]:
    print(segment)