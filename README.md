# Asset Survey App — Architecture & Build Plan

A mobile-first field survey app where workers record video of each room, Claude Vision AI detects and labels physical assets (furniture, equipment) from extracted frames, workers review/correct the results, and surveys are submitted as structured reports for relocation and moving companies.

---

## Table of Contents

- [Asset Survey App — Architecture \& Build Plan](#asset-survey-app--architecture--build-plan)
  - [Table of Contents](#table-of-contents)
  - [Overview](#overview)
    - [User Flow](#user-flow)
  - [Architecture](#architecture)
    - [Key Design Decisions](#key-design-decisions)
  - [Tech Stack](#tech-stack)
    - [Backend](#backend)
    - [Frontend](#frontend)
    - [Infrastructure](#infrastructure)
  - [Project Structure](#project-structure)
  - [Phase 1 — Backend API](#phase-1--backend-api)
    - [Goal](#goal)
    - [Steps](#steps)
  - [Phase 2 — Frontend Shell](#phase-2--frontend-shell)
    - [Goal](#goal-1)
    - [Steps](#steps-1)
  - [Phase 3 — Camera \& Detection](#phase-3--camera--detection)
    - [Goal](#goal-2)
    - [Steps](#steps-2)
  - [Phase 4 — Review \& Edit Screen](#phase-4--review--edit-screen)
    - [Goal](#goal-3)
    - [Steps](#steps-3)
  - [Phase 5 — Survey Flow](#phase-5--survey-flow)
    - [Goal](#goal-4)
    - [Steps](#steps-4)
  - [Phase 6 — Submit \& Export](#phase-6--submit--export)
    - [Goal](#goal-5)
    - [Steps](#steps-5)
  - [Phase 7 — Storage \& Deploy](#phase-7--storage--deploy)
    - [Steps](#steps-6)
  - [Local Dev Setup](#local-dev-setup)
  - [Environment Variables](#environment-variables)
    - [Backend `.env`](#backend-env)
    - [Frontend `.env`](#frontend-env)
  - [API Reference](#api-reference)
  - [Cost Estimate](#cost-estimate)
  - [Build Order Summary](#build-order-summary)

---

## Overview

### User Flow

```
Start Survey
    ↓
Enter location + surveyor name
    ↓
Name an area (e.g. "Server Room")
    ↓
Record video walking through the area
    ↓
App extracts key frames (every N seconds or scene change)
    ↓
AI detects items in each frame → deduplicates across frames
    ↓
Worker reviews → rename / delete / add items
    ↓
Confirm area → next area?
    ↓  (repeat for each area)
Survey summary → submit
    ↓
CSV report generated
```

---

## Architecture

```
┌─────────────────────────────────────────────┐
│              Mobile Browser (PWA)            │
│                                              │
│  Video Recording → Canvas Overlay → Review  │
│                                              │
└──────────────────┬──────────────────────────┘
                   │ HTTPS (multipart video upload)
                   ▼
┌─────────────────────────────────────────────┐
│           FastAPI Backend (Python)           │
│                                             │
│  POST /detect-video  → extract frames       │
│                      → Claude Vision (each) │
│                      → deduplicate items    │
│  POST /submit       → S3 upload + CSV write │
│  GET  /surveys      → list past surveys     │
│                                             │
└──────────┬──────────────────┬───────────────┘
           │                  │
           ▼                  ▼
   ┌───────────────┐   ┌─────────────────┐
   │  AWS Bedrock  │   │   AWS S3        │
   │  Claude Haiku │   │  (videos,       │
   │  (Vision)     │   │   frames + CSV) │
   └───────────────┘   └─────────────────┘
```

### Key Design Decisions

| Decision | Choice | Reason |
|---|---|---|
| Detection model | AWS Bedrock — Claude 3 Haiku | Cheapest Claude model, stays in AWS ecosystem, same bill as S3 |
| Bounding boxes | Percentage-based coords | Resolution-independent across all phone sizes |
| Frontend | React PWA | No app store, works in mobile Safari/Chrome |
| Backend | FastAPI | Lightweight, async, easy to deploy on Lambda |
| Storage | S3 + JSON (start simple) | No DB to manage initially; upgrade later |

---

## Tech Stack

### Backend
- **Python 3.11+**
- **FastAPI** — REST API framework
- **boto3** — AWS Bedrock (Claude Vision) calls + S3 uploads
- **Pillow** — image resizing before API call (reduce cost)
- **ffmpeg** (system binary) — video frame extraction
- **python-multipart** — file uploads

### Frontend
- **React 18** (Create React App or Vite)
- **Canvas API** — draw bounding boxes on photos
- **Zustand** — lightweight state management for survey session
- **Axios** — HTTP calls to backend

### Infrastructure
- **AWS S3** — image and report storage
- **AWS Lambda + API Gateway** OR **EC2 t3.micro** — backend hosting
- **Netlify / S3 static hosting** — frontend hosting

---

## Project Structure

```
asset-survey/
├── backend/
│   ├── main.py              # FastAPI app entry point
│   ├── routes/
│   │   ├── detect.py        # POST /detect (single image) + POST /detect-video
│   │   └── survey.py        # POST /submit, GET /surveys
│   ├── services/
│   │   ├── claude.py        # Claude Vision API calls
│   │   ├── image.py         # Image resize/prep
│   │   ├── video.py         # Frame extraction via ffmpeg
│   │   └── storage.py       # S3 upload/download
│   ├── models.py            # Pydantic data models
│   ├── requirements.txt
│   └── .env
│
└── frontend/
    ├── public/
    │   └── manifest.json    # PWA manifest
    ├── src/
    │   ├── App.jsx
    │   ├── pages/
    │   │   ├── Home.jsx          # Start / past surveys
    │   │   ├── SurveySetup.jsx   # Location + surveyor name
    │   │   ├── AreaCapture.jsx   # Camera + detect
    │   │   ├── ReviewScreen.jsx  # Bounding boxes + edit
    │   │   ├── SurveySummary.jsx # All areas overview
    │   │   └── Submitted.jsx     # Confirmation
    │   ├── components/
    │   │   ├── CameraCapture.jsx # Camera/upload component
    │   │   ├── BoundingBoxCanvas.jsx  # Canvas overlay
    │   │   ├── ItemList.jsx      # Editable item list
    │   │   └── AreaCard.jsx      # Summary card per area
    │   ├── store/
    │   │   └── surveyStore.js    # Zustand store
    │   └── api/
    │       └── client.js         # Axios API calls
    └── package.json
```

---

## Phase 1 — Backend API

### Goal
Get a working `/detect-video` endpoint that accepts a video, extracts frames, runs detection on each, and returns deduplicated items with bounding boxes.

### Steps

**1.1 — Create project and install dependencies**
```bash
mkdir asset-survey && cd asset-survey
mkdir backend && cd backend
python -m venv venv && source venv/bin/activate
pip install fastapi uvicorn boto3 python-multipart pillow python-dotenv
pip freeze > requirements.txt
# Also need ffmpeg system binary:
sudo apt install ffmpeg          # Ubuntu/Debian
# brew install ffmpeg            # macOS
```

**1.2 — Create `.env`**
```
# Bedrock uses AWS SSO credentials — run `aws sso login` first
AWS_PROFILE=default
AWS_S3_BUCKET=asset-survey-uploads
AWS_REGION=ap-southeast-2
BEDROCK_REGION=ap-southeast-2
```

> **Note:** If Claude 3 Haiku is not yet available in `ap-southeast-2`, set `BEDROCK_REGION=us-east-1`. Cross-region invocation works fine for low-volume apps.

**1.3 — Create `models.py`**

Define Pydantic models for:
- `BoundingBox` — x, y, width, height (all 0–100, percentage-based)
- `DetectedItem` — label, confidence, bbox
- `DetectionResult` — list of DetectedItem
- `AreaResult` — area name, image URL, list of DetectedItem
- `Survey` — id, location, surveyor, date, list of AreaResult

**1.4 — Create `services/claude.py`**

The Claude Vision prompt (critical — get this right first):

```python
DETECTION_PROMPT = """
Analyze this image and detect all physical assets present.

Return ONLY a JSON array with no other text. Each item:
{
  "label": "descriptive name of the item",
  "confidence": "high" | "medium" | "low",
  "bbox": {
    "x": <left edge, 0-100 % of image width>,
    "y": <top edge, 0-100 % of image height>,
    "width": <width, 0-100 % of image width>,
    "height": <height, 0-100 % of image height>
  }
}

Rules:
- Only detect physical assets (furniture, equipment, appliances, devices)
- Ignore people, walls, floors, ceilings, windows
- Use clear descriptive labels (e.g. "office chair", "27-inch monitor", "fire extinguisher")
- Minimum confidence: only include items you can clearly identify
"""
```

Call Bedrock using `boto3` — the message format is identical to the Anthropic SDK, only the client changes:

```python
import boto3
import json
import os

client = boto3.client("bedrock-runtime", region_name=os.getenv("BEDROCK_REGION", "ap-southeast-2"))

def detect_items(image_base64: str) -> list:
    response = client.invoke_model(
        modelId="anthropic.claude-3-haiku-20240307-v1:0",
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": image_base64
                            }
                        },
                        { "type": "text", "text": DETECTION_PROMPT }
                    ]
                }
            ]
        })
    )
    body = json.loads(response["body"].read())
    return json.loads(body["content"][0]["text"])
```

> **IAM requirement:** The role or user running the backend needs `bedrock:InvokeModel` permission on `arn:aws:bedrock:ap-southeast-2::foundation-model/anthropic.claude-3-haiku-20240307-v1:0`. Also enable model access in the AWS Bedrock console first (takes ~1 minute).

**1.5 — Create `services/image.py`**

Before sending to Claude:
- Resize image to max 1200px on longest side (reduces tokens = reduces cost)
- Convert to JPEG at 85% quality
- Encode as base64

**1.6 — Create `services/video.py`**

Frame extraction via ffmpeg:
```python
import subprocess, tempfile, os
from PIL import Image
from pathlib import Path

FRAME_INTERVAL_SECONDS = 2  # extract a frame every 2 seconds

def extract_frames(video_bytes: bytes) -> list[bytes]:
    frames: list[bytes] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        video_path = Path(tmpdir) / "input.mp4"
        video_path.write_bytes(video_bytes)

        # ffmpeg: extract one JPEG per interval
        subprocess.run([
            "ffmpeg", "-i", str(video_path),
            "-vf", f"fps=1/{FRAME_INTERVAL_SECONDS}",
            "-q:v", "2",
            f"{tmpdir}/frame_%04d.jpg"
        ], capture_output=True, check=True)

        for f in sorted(Path(tmpdir).glob("frame_*.jpg")):
            frames.append(f.read_bytes())
    return frames
```

**1.7 — Create `routes/detect.py`**

Two endpoints:

```
POST /detect
  - Accept: multipart/form-data (image file)
  - Resize image
  - Call Claude Vision
  - Parse JSON response
  - Return: DetectionResult

POST /detect-video
  - Accept: multipart/form-data (video file)
  - Extract frames via ffmpeg (1 frame every 2 seconds)
  - Run detection on each frame
  - Deduplicate items across frames (merge by label, keep highest confidence)
  - Return: DetectionResult
```

**1.8 — Create `main.py`**

Wire up FastAPI, CORS (allow localhost:3000 for dev), and include routers.

**1.9 — Test**
```bash
# Terminal 1 — backend
uvicorn main:app --reload --port 8000

# Terminal 2 — test image endpoint
curl -X POST http://localhost:8000/detect \
  -F "image=@/path/to/test-photo.jpg"

# Test video endpoint
curl -X POST http://localhost:8000/detect-video \
  -F "video=@/path/to/room-walkthrough.mp4"
```

Expected response (both endpoints):
```json
{
  "items": [
    { "label": "office chair", "confidence": "high", "bbox": { "x": 10, "y": 20, "width": 15, "height": 30 } },
    { "label": "laptop", "confidence": "high", "bbox": { "x": 40, "y": 35, "width": 10, "height": 8 } }
  ]
}
```

---

## Phase 2 — Frontend Shell

### Goal
Create the React app with all screens wired up (empty screens are fine), navigation working, and Zustand store set up.

### Steps

**2.1 — Create React app**
```bash
cd ..  # back to asset-survey/
npx create-react-app frontend
cd frontend
npm install zustand axios
```

**2.2 — Set up Zustand store (`store/surveyStore.js`)**

Store should hold:
- Survey metadata (location, surveyor, date)
- Current area name
- List of completed areas (each with photo + detected items)
- Survey status (setup / capturing / reviewing / summary / submitted)

**2.3 — Create page components (empty shells)**

Each page just renders its name for now. Wire up with React Router:
- `/` → Home
- `/setup` → SurveySetup
- `/capture` → AreaCapture
- `/review` → ReviewScreen
- `/summary` → SurveySummary
- `/submitted` → Submitted

**2.4 — Mobile-first CSS**

Set viewport meta, max-width, touch-friendly button sizes (min 44px tap targets).

---

## Phase 3 — Camera & Detection

### Goal
Worker can record a video of a room (or upload one), it gets sent to the backend, and bounding boxes appear drawn over the extracted frames on a canvas.

### Steps

**3.1 — Build `CameraCapture.jsx`**

Two modes:
- **Mobile**: `<input type="file" accept="video/*" capture="environment">` — triggers native video camera
- **Desktop (testing)**: same input without `capture` attribute — shows file picker

On capture: show video preview with playback controls, then "Detect Items" button.

**3.2 — Build `BoundingBoxCanvas.jsx`**

```
<div style="position: relative">
  <img src={photoDataUrl} />
  <canvas style="position: absolute; top: 0; left: 0" />
</div>
```

On mount or when detectedItems changes:
- Set canvas width/height to match rendered image size
- For each item, convert percentage bbox to pixels
- Draw rectangle (stroke, no fill)
- Draw label above rectangle with background pill

Color code by confidence: green = high, amber = medium, red = low.

**3.3 — Build `BoundingBoxCanvas.jsx`**

```
<div style="position: relative">
  <img src={firstFrameDataUrl} />
  <canvas style="position: absolute; top: 0; left: 0" />
</div>
```

On mount or when detectedItems changes:
- Set canvas width/height to match rendered image size
- For each item, convert percentage bbox to pixels
- Draw rectangle (stroke, no fill)
- Draw label above rectangle with background pill

Color code by confidence: green = high, amber = medium, red = low.

**3.4 — Connect to backend**

In `api/client.js`:
```javascript
export async function detectVideo(videoFile) {
  const formData = new FormData();
  formData.append('video', videoFile);
  const response = await axios.post('http://localhost:8000/detect-video', formData);
  return response.data;
}
```

**3.5 — Wire up in `AreaCapture.jsx`**

1. User records video → preview with playback
2. User taps "Detect Items" → loading spinner (video upload + frame extraction)
3. Response comes back → pass items + first frame image to ReviewScreen via store

---

## Phase 4 — Review & Edit Screen

### Goal
Worker sees the photo with bounding boxes. Below it, a list of detected items they can rename, delete, or add to manually.

### Steps

**4.1 — Layout**

```
[ Photo with bounding boxes drawn on canvas ]

Detected Items (3)
┌─────────────────────────────┐
│ 🟢 Office chair        [✏️] [🗑️] │
│ 🟢 27-inch monitor     [✏️] [🗑️] │
│ 🟡 Laptop              [✏️] [🗑️] │
└─────────────────────────────┘

[ + Add item manually ]

[ ✅ Confirm Area ]
```

**4.2 — Interactions**

- **Rename**: tap ✏️ → inline text input replaces label
- **Delete**: tap 🗑️ → item removed from list AND bounding box disappears from canvas
- **Add manually**: tap "+ Add item" → text input appears, no bounding box (that's fine)
- **Tap bounding box on canvas**: highlight corresponding item in list below
- **Confirm Area**: saves area to Zustand store → goes back to AreaCapture for next area or to summary

**4.3 — Sync canvas ↔ list**

When items list changes (delete/add), redraw canvas. Use `useEffect` watching the items array.

---

## Phase 5 — Survey Flow

### Goal
Multi-area walkthrough works end to end: setup → area 1 → area 2 → ... → summary.

### Steps

**5.1 — SurveySetup screen**

Form fields:
- Location name (text input, required)
- Surveyor name (text input, required)
- Date (auto-filled to today, editable)

On submit → navigate to AreaCapture.

**5.2 — Area loop**

After confirming an area in ReviewScreen:
- Show dialog: "Add another area?" → Yes / No, go to summary
- If Yes: ask for next area name → back to AreaCapture
- Area name examples: "Reception", "Server Room 1", "Warehouse Bay A"

**5.3 — SurveySummary screen**

List each completed area with:
- Area name
- Thumbnail of photo
- Count of items detected
- Tap to expand → see item list
- Option to go back and re-capture an area

"Submit Survey" button at bottom.

---

## Phase 6 — Submit & Export

### Goal
Completed survey uploads to backend, a PDF/CSV report is generated, download link appears.

### Steps

**6.1 — Backend `POST /submit` endpoint**

Accepts:
```json
{
  "surveyId": "uuid",
  "location": "Building A, Floor 2",
  "surveyor": "John Smith",
  "date": "2026-06-16",
  "areas": [
    {
      "name": "Server Room",
      "imageBase64": "...",
      "items": [
        { "label": "rack server", "confidence": "high", "bbox": {...} }
      ]
    }
  ]
}
```

Steps in endpoint:
1. Upload each area image to S3
2. Build survey JSON, save to S3 as `surveys/{surveyId}/data.json`
3. Generate CSV (Python's `csv` module — trivial)
4. Return S3 URLs for images + download URL for CSV

**6.2 — CSV format**

```
Survey ID, Location, Surveyor, Date, Area, Item, Confidence
abc-123, Building A, John Smith, 2026-06-16, Server Room, Rack server, high
abc-123, Building A, John Smith, 2026-06-16, Server Room, UPS unit, medium
```

**6.3 — Submitted screen**

Show:
- ✅ Survey submitted successfully
- Survey ID
- Download CSV button
- Start new survey button

---

## Phase 7 — Storage & Deploy

### Steps

**7.1 — Enable Bedrock model access**

```
AWS Console → Bedrock → Model access → Request access to Claude 3 Haiku
```
Approval takes ~1 minute. Do this before writing any code — without it, all API calls will return an access denied error.

**7.2 — S3 bucket setup**

```bash
aws s3 mb s3://asset-survey-uploads --region ap-southeast-2
# Set bucket policy for private access (signed URLs for downloads)
```

**7.3 — Backend deploy options (pick one)**

| Option | Cost | Effort | Best for |
|---|---|---|---|
| AWS Lambda + API Gateway | ~$0/mo for low volume | Medium | Serverless, scale to zero |
| EC2 t3.micro | ~$8/mo | Low | Simple, always on |
| Railway.app | Free tier available | Lowest | Quickest to start |

For solo/small team: **Railway.app** is fastest to get running.

**7.4 — Frontend deploy**

```bash
npm run build
# Deploy /build folder to:
# - Netlify (drag and drop, free)
# - AWS S3 static hosting + CloudFront
```

**7.5 — PWA manifest (`public/manifest.json`)**

```json
{
  "name": "Asset Survey",
  "short_name": "Survey",
  "display": "standalone",
  "start_url": "/",
  "background_color": "#ffffff",
  "theme_color": "#1a73e8",
  "icons": [{ "src": "icon-192.png", "sizes": "192x192", "type": "image/png" }]
}
```

This makes the app installable on Android/iOS home screens like a native app.

---

## Local Dev Setup

```bash
# Terminal 1 — Backend
cd asset-survey/backend
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 — Frontend
cd asset-survey/frontend
npm start  # runs on localhost:3000

# Test on your phone (same WiFi):
# Open http://192.168.x.x:3000 on phone browser
# Find your IP: ip addr show | grep 'inet '
```

---

## Environment Variables

### Backend `.env`
```
# Bedrock uses AWS SSO credentials — run `aws sso login` first
AWS_PROFILE=default
AWS_S3_BUCKET=asset-survey-uploads
AWS_REGION=ap-southeast-2
BEDROCK_REGION=ap-southeast-2
ALLOWED_ORIGINS=http://localhost:3000,https://your-frontend-url.com
```

### Frontend `.env`
```
REACT_APP_API_URL=http://localhost:8000
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|---|
| POST | `/detect` | Accept single image, return detected items + bboxes |
| POST | `/detect-video` | Accept video, extract frames, detect items, deduplicate |
| POST | `/submit` | Submit full survey, get back report URLs |
| GET | `/surveys` | List past surveys |
| GET | `/surveys/{id}` | Get single survey detail |

---

## Cost Estimate

| Item | Cost |
|---|---|---|
| AWS Bedrock — Claude 3 Haiku (detection) | ~$0.003–0.008 per frame |
| 100 surveys × 30 sec video × 2s interval = 15 frames per area | ~$4.50–12.00 per 100 surveys |
| AWS S3 (videos, frames + CSV) | ~$0.10/month for low volume |
| Backend (Railway free tier) | $0 |
| Frontend (Netlify free tier) | $0 |
| **Total for 100 surveys (5 areas each)** | **~$7–20** |

> All AWS charges (Bedrock + S3) appear on a single AWS invoice — no separate Anthropic billing account needed.

---

## Build Order Summary

| Phase | What | Time estimate |
|---|---|---|
| 1 | FastAPI + Claude Vision detect endpoint | 2–3 hrs |
| 2 | React shell + routing + Zustand store | 2 hrs |
| 3 | Video recording + canvas bounding boxes | 3–4 hrs |
| 4 | Review & edit screen | 2–3 hrs |
| 5 | Multi-area survey flow | 2 hrs |
| 6 | Submit + CSV export | 2–3 hrs |
| 7 | S3 storage + deploy | 2 hrs |
| **Total** | | **~15–20 hrs** |