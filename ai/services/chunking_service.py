def create_chunks(
    segments,
    target_duration=30,
    overlap_duration=10
):

    chunks = []

    current_chunk = []
    current_start = None

    for segment in segments:

        if current_start is None:
            current_start = segment["start"]

        current_chunk.append(segment)

        duration = (
            current_chunk[-1]["end"]
            - current_start
        )

        if duration >= target_duration:

            chunks.append(
                {
                    "chunk_index": len(chunks),
                    "text": " ".join(
                        s["text"]
                        for s in current_chunk
                    ),
                    "start": current_chunk[0]["start"],
                    "end": current_chunk[-1]["end"]
                }
            )

            overlap_segments = []

            for s in reversed(current_chunk):

                overlap_segments.insert(0, s)

                overlap_length = (
                    current_chunk[-1]["end"]
                    - overlap_segments[0]["start"]
                )

                if overlap_length >= overlap_duration:
                    break

            current_chunk = overlap_segments

            current_start = current_chunk[0]["start"]

    if current_chunk:

        chunks.append(
            {
                "chunk_index": len(chunks),
                "text": " ".join(
                    s["text"]
                    for s in current_chunk
                ),
                "start": current_chunk[0]["start"],
                "end": current_chunk[-1]["end"]
            }
        )

    return chunks