import io
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image

from app.inference import FoodClassifier

ROOT = Path(__file__).resolve().parent.parent
ALLERGENS_PATH = ROOT / "frontend" / "src" / "allergens.json"
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

allergen_db = json.loads(ALLERGENS_PATH.read_text(encoding="utf-8"))
_classifier = None


def get_classifier():
    global _classifier
    if _classifier is None:
        _classifier = FoodClassifier()
        print(f"Loaded model from {_classifier.source}", flush=True)
    return _classifier


@asynccontextmanager
async def lifespan(_app):
    # Load at startup so the first user request isn't slow
    if os.getenv("SKIP_WARMUP") != "1":
        get_classifier()
    yield


app = FastAPI(title="AllergenSafe Inference API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"msg": "backend is alive", "model_loaded": _classifier is not None}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict/")
async def predict(file: UploadFile = File(...)):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "File must be an image")
    contents = await file.read()
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Image must be under 10 MB")
    try:
        image = Image.open(io.BytesIO(contents)).convert("RGB")
    except Exception:
        raise HTTPException(400, "Invalid image")

    top = await run_in_threadpool(get_classifier().top_k, image, 3)
    results = []
    for idx, name, score in top:
        entry = allergen_db.get(name, {})
        results.append({
            "class_index": idx,
            "rawName": name,
            "confidence": score,
            "allergens": entry.get("allergens"),
            "ingredients": entry.get("ingredients"),
        })
    return {"prediction": results[0], "top": results}
