import json
import os


def save_transcript(
    lecture_id,
    segments
):

    os.makedirs(
        "data",
        exist_ok=True
    )

    path = f"data/{lecture_id}.json"

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            segments,
            file,
            ensure_ascii=False,
            indent=2
        )

    return path