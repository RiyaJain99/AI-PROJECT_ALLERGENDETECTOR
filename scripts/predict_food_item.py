"""Predict the dish in one photo and list its allergens.

Usage: python scripts/predict_food_item.py path/to/photo.jpg [--model models/vit-food101]
"""
import argparse
import json
from pathlib import Path

import torch
from PIL import Image
from transformers import ViTForImageClassification, ViTImageProcessor

ROOT = Path(__file__).resolve().parent.parent

p = argparse.ArgumentParser()
p.add_argument("image")
p.add_argument("--model", default=str(ROOT / "models" / "vit-food101"))
args = p.parse_args()

processor = ViTImageProcessor.from_pretrained(args.model)
model = ViTForImageClassification.from_pretrained(args.model).eval()
allergens = json.loads((ROOT / "frontend" / "src" / "allergens.json").read_text())

inputs = processor(images=Image.open(args.image).convert("RGB"), return_tensors="pt")
with torch.no_grad():
    probs = model(**inputs).logits.softmax(-1)[0]
for score, idx in zip(*probs.topk(3)):
    name = model.config.id2label[idx.item()]
    print(f"{name:25s} {score:.1%}  allergens: {allergens.get(name, {}).get('allergens', 'no data')}")
