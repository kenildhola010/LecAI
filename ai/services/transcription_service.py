# pyrefly: ignore [missing-import]
from faster_whisper import WhisperModel

model = WhisperModel("base")


def transcribe_audio(audio_path):

    segments, info = model.transcribe(audio_path)

    result = []

    for segment in segments:

        result.append(
            {
                "text": segment.text.strip(),
                "start": segment.start,
                "end": segment.end
            }
        )

    info_dict = {
        "language": info.language,
        "duration": info.duration,
        "language_probability": info.language_probability
    }

    return result, info_dict