"""Week 9 demo D2: images as input. Strip location data from one sample photo, then ask Claude one
yes/no question about it with a schema.

    python -m demos.w9_photo_question [path/to/photo.jpg]

Not the child-update pipeline: the question here is about the setting, not about other children.
"""
import base64
import sys
from pathlib import Path

from PIL import Image
from pydantic import BaseModel

from bw import config, llm

OUT = Path("traces/demo_photo.jpg")


class PhotoAnswer(BaseModel):
    outdoors: bool
    note: str


def strip(src: str) -> tuple[int, int]:
    """Re-encode without EXIF. Returns (EXIF tags before, EXIF tags after)."""
    OUT.parent.mkdir(exist_ok=True)
    with Image.open(src) as im:
        before = len(im.getexif())
        im.convert("RGB").save(OUT, "JPEG", quality=90)
    with Image.open(OUT) as im:
        return before, len(im.getexif())


def ask(path: Path) -> PhotoAnswer:
    image = {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(path.read_bytes()).decode()}}
    return llm.parse("demo_photo", "Answer about the photo only. If you cannot tell, say so in the note.",
                     [image, {"type": "text", "text": "Was this photo taken outdoors?"}], PhotoAnswer,
                     offline=lambda: PhotoAnswer(outdoors=False, note="[OFFLINE STAND-IN] not looked at"),
                     max_tokens=500)


def main(src: str = "data/photos/k001_1.jpg"):
    before, after = strip(src)
    print(f"EXIF tags: {before} before, {after} after")
    a = ask(OUT)
    print(f"outdoors={a.outdoors} ({a.note}) [{config.LLM_MODE}]")
    return before, after, a


if __name__ == "__main__":
    main(*sys.argv[1:2])
