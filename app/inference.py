"""PyTorch-free inference: ONNX Runtime + NumPy, small enough for a 512 MB free-tier server.

Preprocessing matches ViTImageProcessor used in training/eval: resize to 224x224 (bilinear),
scale to [0, 1], normalise with mean 0.5 / std 0.5.
"""
import json
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOCAL_DIR = ROOT / "models" / "onnx"
HF_MODEL_ID = os.getenv("HF_MODEL_ID", "rjisgreat/allergensafe-vit-food101")
ONNX_FILE = os.getenv("ONNX_FILE", "model_quantized.onnx")


def preprocess(images):
    """List of PIL images -> float32 array (N, 3, 224, 224)."""
    batch = np.stack([
        np.asarray(img.convert("RGB").resize((224, 224), Image.BILINEAR), dtype=np.float32) for img in images
    ])
    batch = (batch / 255.0 - 0.5) / 0.5
    return batch.transpose(0, 3, 1, 2).copy()


class FoodClassifier:
    def __init__(self):
        model_path, labels_path = LOCAL_DIR / ONNX_FILE, LOCAL_DIR / "labels.json"
        if not model_path.exists():  # download from the Hugging Face Hub (cached after the first run)
            from huggingface_hub import hf_hub_download
            model_path = Path(hf_hub_download(HF_MODEL_ID, f"onnx/{ONNX_FILE}"))
            labels_path = Path(hf_hub_download(HF_MODEL_ID, "onnx/labels.json"))
        opts = ort.SessionOptions()
        # On small shared instances (e.g. Render free, 0.1 CPU) one thread avoids contention; 0 = all cores
        threads = int(os.getenv("ORT_THREADS", "0"))
        opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = threads
        self.session = ort.InferenceSession(str(model_path), opts, providers=["CPUExecutionProvider"])
        self.labels = json.loads(Path(labels_path).read_text())
        self.source = str(model_path)

    def logits(self, images):
        return self.session.run(None, {"pixel_values": preprocess(images)})[0]

    def top_k(self, image, k=3):
        z = self.logits([image])[0]
        p = np.exp(z - z.max())
        p /= p.sum()
        idx = np.argsort(-p)[:k]
        return [(int(i), self.labels[i], float(p[i])) for i in idx]
