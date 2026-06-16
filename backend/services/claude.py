import json
import os
import re
from functools import cache

import boto3

DETECTION_PROMPT = """
Analyze this image and detect all movable / relocatable furniture items.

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

RULES - Read carefully:
- ONLY detect freestanding movable furniture: sofas, chairs, tables, desks, cabinets, dressers, nightstands, bookshelves, storage units, ottomans, benches, stools, beds, mattresses, floor lamps, free-standing shelving, TVs (on stands), office chairs. If it cannot be picked up and carried by 1-2 people, do NOT include it.
- Treat each piece of furniture as ONE whole item — do not split into sub-items (e.g. a sofa with pillows = "sofa", not "sofa + pillows")
- EXCLUDE absolutely: plants, trees, light fixtures, pendant lights, ceiling lights, wall art, mirrors (unless freestanding), wall shelves, built-in cabinets, rugs, curtains, blinds, decorative objects, vases, bowls, dishes, glassware, sculptures, baskets, books, magazines, tableware, pillows, cushions, blankets, people, walls, floors, ceilings, windows, doors, signs, soundbars, electronics smaller than a TV
- Use consistent labels across frames — use the same label for the same piece of furniture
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
    if start == -1:
        return []
    decoder = json.JSONDecoder()
    result, _ = decoder.raw_decode(text, start)
    return result
