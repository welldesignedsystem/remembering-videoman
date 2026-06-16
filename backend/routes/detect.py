from datetime import datetime

from fastapi import APIRouter, UploadFile, File
from PIL import Image

from backend.models import DetectionResult, DetectedItem
from backend.services.image import resize_image, image_to_base64, save_item_crops
from backend.services.claude import detect_items
from backend.services.video import extract_frames

router = APIRouter()

_STOP_WORDS = {"a", "an", "the", "with", "in", "on", "at", "and", "or", "of", "for", "style", "set",
               "back", "front", "left", "right", "center", "centre", "foreground", "background",
               "side", "top", "bottom", "near", "far", "behind", "beside"}

_NON_MOVABLE_KEYWORDS = {"plant", "potted", "tree", "light", "pendant", "lamp", "fixture",
                         "mirror", "wall", "shelf", "rug", "curtain", "blind", "vase", "bowl",
                         "dish", "glass", "sculpture", "basket", "book", "magazine", "pillow",
                         "cushion", "blanket", "soundbar", "sign", "art", "decorative", "candle",
                         "holder", "stemware", "placemat", "plate"}

_SIMILARITY_THRESHOLD = 0.3

_SYNONYMS = {
    "tv": "television",
    "t.v.": "television",
    "flat-screen": "television",
    "sofa": "sofa",
    "couch": "sofa",
    "settee": "sofa",
    "dresser": "dresser",
    "bureau": "dresser",
    "bookcase": "bookshelf",
    "table": "table",
    "desk": "desk",
}


def _label_tokens(label: str) -> set[str]:
    text = label.lower().replace("/", " ").replace("-", " ").replace("(", " ").replace(")", " ")
    words = text.split()
    normalized = {_SYNONYMS.get(w, w) for w in words}
    return normalized - _STOP_WORDS


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _bbox_area(item: dict) -> float:
    b = item.get("bbox", {})
    return b.get("width", 0) * b.get("height", 0)


def _is_movable(item: dict) -> bool:
    label = item.get("label", "").lower()
    tokens = set(label.split())
    return not tokens & _NON_MOVABLE_KEYWORDS


def _deduplicate(
    framed_items: list[tuple[int, list[dict]]],
) -> list[tuple[int, dict]]:
    groups: list[dict] = []
    for frame_idx, items in framed_items:
        for item in items:
            if not _is_movable(item):
                continue
            tokens = _label_tokens(item["label"])
            area = _bbox_area(item)

            best_idx = -1
            best_score = 0.0
            for i, g in enumerate(groups):
                score = _jaccard(tokens, g["tokens"])
                if score > best_score:
                    best_score = score
                    best_idx = i

            if best_idx >= 0 and best_score >= _SIMILARITY_THRESHOLD:
                if area > groups[best_idx]["area"]:
                    groups[best_idx] = {"tokens": tokens, "frame_idx": frame_idx, "item": item, "area": area}
            else:
                groups.append({"tokens": tokens, "frame_idx": frame_idx, "item": item, "area": area})

    return [(g["frame_idx"], g["item"]) for g in groups]


@router.post("/detect", response_model=DetectionResult)
async def detect(image: UploadFile = File(...)):
    image_bytes = await image.read()
    img = resize_image(image_bytes)
    image_base64 = image_to_base64(img)
    raw_items = detect_items(image_base64)
    items = [DetectedItem(**item) for item in raw_items]
    return DetectionResult(items=items)


@router.post("/detect-video", response_model=DetectionResult)
async def detect_video(video: UploadFile = File(...)):
    video_bytes = await video.read()
    frame_bytes_list = extract_frames(video_bytes)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    framed: list[tuple[int, list[dict]]] = []
    resized_images: list[Image.Image] = []

    for frame_bytes in frame_bytes_list:
        img = resize_image(frame_bytes)
        resized_images.append(img)
        raw_items = detect_items(image_to_base64(img))
        framed.append((len(resized_images) - 1, raw_items))

    merged = _deduplicate(framed)
    for frame_idx, item in merged:
        img = resized_images[frame_idx]
        save_item_crops(img, [item], stamp, frame_idx)

    items = [DetectedItem(**item) for _, item in merged]
    return DetectionResult(items=items)
