from pydantic import BaseModel
from enum import Enum
from datetime import date


class Confidence(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class BoundingBox(BaseModel):
    x: float       # left edge, 0–100 % of image width
    y: float       # top edge, 0–100 % of image height
    width: float   # 0–100 % of image width
    height: float  # 0–100 % of image height


class DetectedItem(BaseModel):
    label: str
    description: str
    estimated_width_cm: float
    estimated_height_cm: float
    estimated_depth_cm: float
    dimensions_justification: str
    confidence: Confidence
    bbox: BoundingBox


class DetectionResult(BaseModel):
    items: list[DetectedItem]


class AreaResult(BaseModel):
    name: str
    image_url: str
    items: list[DetectedItem]


class Survey(BaseModel):
    id: str
    location: str
    surveyor: str
    date: date
    areas: list[AreaResult]
