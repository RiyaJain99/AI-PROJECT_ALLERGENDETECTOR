import io
import json
import os
from pathlib import Path

import torch
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
from transformers import ViTForImageClassification, ViTImageProcessor

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = Path(os.getenv("MODEL_DIR", ROOT / "models" / "vit-food101"))  # output of scripts/train_food_detector.py
ALLERGENS_PATH = ROOT / "frontend" / "src" / "allergens.json"
HF_MODEL_ID = os.getenv("HF_MODEL_ID", "rjisgreat/allergensafe-vit-food101")  # used if models/vit-food101 is missing
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

app = FastAPI(title="AllergenSafe Inference API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

allergen_db = json.loads(ALLERGENS_PATH.read_text(encoding="utf-8")) if ALLERGENS_PATH.exists() else {}

_model = None
_processor = None


def load_model():
    global _model, _processor
    if _model is not None:
        return _model, _processor

    weights = MODEL_DIR / "model.safetensors"
    # Git LFS pointers are ~130 bytes; real weights are ~343 MB
    source = MODEL_DIR if weights.exists() and weights.stat().st_size > 1024 else HF_MODEL_ID
    _processor = ViTImageProcessor.from_pretrained(source)
    _model = ViTForImageClassification.from_pretrained(source)
    _model.to(DEVICE).eval()
    print(f"Loaded model from {source}")
    return _model, _processor


@app.on_event("startup")
def warm_up():
    # Load at startup so the first user request isn't slow
    if os.getenv("SKIP_WARMUP") != "1":
        load_model()


@app.get("/")
def root():
    return {"msg": "backend is alive", "model_loaded": _model is not None}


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

    model, processor = load_model()
    inputs = {k: v.to(DEVICE) for k, v in processor(images=image, return_tensors="pt").items()}
    with torch.no_grad():
        probs = torch.softmax(model(**inputs).logits, dim=-1)[0]
    top = torch.topk(probs, k=3)

    id2label = model.config.id2label
    results = []
    for score, idx in zip(top.values.tolist(), top.indices.tolist()):
        name = id2label.get(idx, f"class_{idx}")
        entry = allergen_db.get(name, {})
        results.append({
            "class_index": idx,
            "rawName": name,
            "confidence": score,
            "allergens": entry.get("allergens"),
            "ingredients": entry.get("ingredients"),
        })

    return {"prediction": results[0], "top": results}
