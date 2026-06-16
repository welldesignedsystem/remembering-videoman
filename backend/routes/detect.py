from datetime import datetime

from fastapi import APIRouter, UploadFile, File
from PIL import Image

from backend.models import DetectionResult, DetectedItem
from backend.services.image import resize_image, image_to_base64, save_item_crops
from backend.services.claude import detect_items
from backend.services.video import extract_frames

router = APIRouter()

_CONFIDENCE_RANK = {"high": 0, "medium": 1, "low": 2}


def _deduplicate(
    framed_items: list[tuple[int, list[dict]]],
) -> list[tuple[int, dict]]:
    best: dict[str, tuple[int, dict]] = {}
    for frame_idx, items in framed_items:
        for item in items:
            label = item["label"].strip().lower()
            existing = best.get(label)
            if existing is None:
                best[label] = (frame_idx, item)
            else:
                existing_rank = _CONFIDENCE_RANK.get(existing[1].get("confidence", "low"), 2)
                new_rank = _CONFIDENCE_RANK.get(item.get("confidence", "low"), 2)
                if new_rank < existing_rank:
                    best[label] = (frame_idx, item)
    return list(best.values())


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
