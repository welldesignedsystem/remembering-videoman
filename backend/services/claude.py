import json
import os
import re
from functools import cache

import boto3

DETECTION_PROMPT = """
Analyze this image and detect all furniture items present.

Return ONLY a JSON array with no other text. Each item:
{
  "label": "descriptive name of the furniture item",
  "description": "brief description of the item (material, colour, style)",
  "estimated_width_cm": <estimated width in centimetres>,
  "estimated_height_cm": <estimated height in centimetres>,
  "estimated_depth_cm": <estimated depth in centimetres>,
  "dimensions_justification": "brief explanation of how dimensions were estimated",
  "confidence": "high" | "medium" | "low",
  "bbox": {
    "x": <left edge, 0-100 % of image width>,
    "y": <top edge, 0-100 % of image height>,
    "width": <width, 0-100 % of image width>,
    "height": <height, 0-100 % of image height>
  }
}

Rules:
- Only detect furniture items: sofas, chairs, tables, desks, cabinets, shelves, beds, dressers, nightstands, bookshelves, storage units, ottomans, benches, stools, etc.
- Treat each piece of furniture as ONE whole item — do not split into sub-items (e.g. a sofa with pillows is "sofa", not "sofa" + "pillows"; a dining table with chairs is "dining set" or "table", not "table" + "chair" + "place setting")
- Ignore: people, walls, floors, ceilings, windows, doors, light fixtures, electrical outlets, switches, plants, rugs, curtains, decorative objects, wall art, signs, tableware, pillows, cushions, blankets
- Use clear descriptive labels (e.g. "brown leather sofa", "wooden dining table", "white bookshelf")
- Minimum confidence: only include items you can clearly identify
"""


@cache
def _get_client():
    return boto3.client(
        "bedrock-runtime",
        region_name=os.getenv("BEDROCK_REGION", "ap-southeast-2"),
    )


def detect_items(image_base64: str) -> list[dict]:
    client = _get_client()
    response = client.invoke_model(
        modelId="au.anthropic.claude-haiku-4-5-20251001-v1:0",
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 8192,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": image_base64,
                            },
                        },
                        {"type": "text", "text": DETECTION_PROMPT},
                    ],
                }
            ],
        }),
    )
    body = json.loads(response["body"].read())
    text = body["content"][0]["text"].strip()
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1 and end > start:
        text = text[start:end+1]
    return json.loads(text)
