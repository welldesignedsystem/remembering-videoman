import base64
import json
from io import BytesIO
from pathlib import Path

from PIL import Image

_MAX_DIMENSION = 1200
_JPEG_QUALITY = 85

ITEMS_DIR = Path(__file__).resolve().parent.parent.parent / "video" / "images_of_items"


def resize_image(image_bytes: bytes) -> Image.Image:
    img = Image.open(BytesIO(image_bytes))
    if img.mode != "RGB":
        img = img.convert("RGB")
    width, height = img.size
    if max(width, height) > _MAX_DIMENSION:
        ratio = _MAX_DIMENSION / max(width, height)
        new_size = (int(width * ratio), int(height * ratio))
        img = img.resize(new_size, Image.LANCZOS)
    return img


def image_to_base64(img: Image.Image) -> str:
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def save_item_crops(
    img: Image.Image,
    items: list[dict],
    stamp: str,
    frame_index: int,
) -> None:
    width, height = img.size
    out_dir = ITEMS_DIR / stamp
    out_dir.mkdir(parents=True, exist_ok=True)

    for i, item in enumerate(items):
        bbox = item["bbox"]
        label_slug = item["label"].strip().lower().replace(" ", "_").replace("/", "_")[:40]
        filename = f"{label_slug}_f{frame_index:04d}_i{i:02d}"

        x = int(bbox["x"] / 100 * width)
        y = int(bbox["y"] / 100 * height)
        w = int(bbox["width"] / 100 * width)
        h = int(bbox["height"] / 100 * height)
        cropped = img.crop((x, y, x + w, y + h))

        cropped.save(out_dir / f"{filename}.jpg", format="JPEG", quality=_JPEG_QUALITY)

        metadata = {
            "label": item["label"],
            "description": item.get("description", ""),
            "estimated_width_cm": item.get("estimated_width_cm", 0),
            "estimated_height_cm": item.get("estimated_height_cm", 0),
            "estimated_depth_cm": item.get("estimated_depth_cm", 0),
            "dimensions_justification": item.get("dimensions_justification", ""),
            "confidence": item.get("confidence", "low"),
            "bbox": bbox,
            "image_file": f"{filename}.jpg",
        }
        (out_dir / f"{filename}.json").write_text(json.dumps(metadata, indent=2))
