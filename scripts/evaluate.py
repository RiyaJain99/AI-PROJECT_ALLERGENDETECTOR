"""Measure top-1 / top-5 accuracy of any Food-101 ViT on the official Food-101 test split.

Usage: python scripts/evaluate.py [model dir or HF id]   (default: models/vit-food101)
       python scripts/evaluate.py --onnx   # the int8 ONNX model the deployed API serves, via app/inference.py
"""
import sys
from pathlib import Path

from torch.utils.data import DataLoader
from torchvision import datasets, transforms

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_food_detector import DATA_DIR, evaluate, get_device  # noqa: E402


class Remap:  # folder index -> model index; a class (not a lambda) so DataLoader workers can pickle it
    def __init__(self, classes, label2id):
        self.m = [label2id[c] for c in classes]

    def __call__(self, i):
        return self.m[i]


def evaluate_onnx():
    """Score exactly the code path the API uses (app/inference.py), so the reported number is the live one."""
    import time
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app.inference import FoodClassifier

    clf = FoodClassifier()
    ds = datasets.ImageFolder(DATA_DIR / "test")
    index = {name: i for i, name in enumerate(clf.labels)}
    correct1 = correct5 = 0
    t0 = time.time()
    for start in range(0, len(ds), 32):
        chunk = ds.samples[start:start + 32]
        logits = clf.logits([Image.open(path) for path, _ in chunk])
        target = np.array([index[ds.classes[c]] for _, c in chunk])
        top5 = np.argsort(-logits, axis=1)[:, :5]
        correct1 += int((top5[:, 0] == target).sum())
        correct5 += int((top5 == target[:, None]).any(axis=1).sum())
        if start % 3200 == 0:
            print(f"{start + len(chunk)}/{len(ds)}  running top-1 {correct1 / (start + len(chunk)):.2%}", flush=True)
    n = len(ds)
    print(f"{clf.source}: test top-1 {correct1 / n:.2%}, top-5 {correct5 / n:.2%} on {n} images "
          f"({(time.time() - t0) / 60:.0f} min)")


def main():
    if "--onnx" in sys.argv:
        return evaluate_onnx()
    from transformers import ViTForImageClassification, ViTImageProcessor
    source = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent / "models" / "vit-food101")
    device = get_device()
    processor = ViTImageProcessor.from_pretrained(source)
    model = ViTForImageClassification.from_pretrained(source).to(device)
    tf = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor(),
                             transforms.Normalize(processor.image_mean, processor.image_std)])
    test_ds = datasets.ImageFolder(DATA_DIR / "test", transform=tf)
    label2id = {v.lower(): int(k) for k, v in model.config.id2label.items()}
    test_ds.target_transform = Remap(test_ds.classes, label2id)
    top1, top5, _ = evaluate(model, DataLoader(test_ds, batch_size=32, num_workers=2), device, model.config.num_labels)
    print(f"{source}: test top-1 {top1:.2%}, top-5 {top5:.2%} on {len(test_ds)} images")


if __name__ == "__main__":
    main()
