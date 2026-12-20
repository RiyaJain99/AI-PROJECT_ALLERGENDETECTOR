"""Fine-tune ViT-Base/16 (ImageNet-21k → 1k pretrained) on Food-101 and report test accuracy.

Data:   run scripts/prepare_food101.py first (creates data/food-101/{train,test}).
Output: models/vit-food101/        Hugging Face format (model.safetensors + config with labels)
        models/vit-food101/metrics.json   test accuracy, per-class accuracy, settings
        models/checkpoints/last.pt         resumable checkpoint (re-run the script to resume)

Usage:  python scripts/train_food_detector.py [--epochs 2] [--batch-size 16] [--lr 3e-5]
        python scripts/train_food_detector.py --benchmark   # time 30 steps, no training
"""
import argparse
import json
import math
import time
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "food-101"
OUT_DIR = ROOT / "models" / "vit-food101"
CKPT = ROOT / "models" / "checkpoints" / "last.pt"
BASE_MODEL = "google/vit-base-patch16-224"


def get_device():
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


@torch.no_grad()
def evaluate(model, loader, device, num_classes):
    model.eval()
    correct1 = correct5 = total = 0
    per_class_correct = torch.zeros(num_classes)
    per_class_total = torch.zeros(num_classes)
    for images, labels in loader:
        images, labels = images.to(device), labels.to(device)
        with torch.autocast(device.type, dtype=torch.float16, enabled=device.type == "cuda"):
            logits = model(pixel_values=images).logits
        top5 = logits.topk(5, dim=-1).indices
        hit1 = top5[:, 0] == labels
        correct1 += hit1.sum().item()
        correct5 += (top5 == labels[:, None]).any(dim=1).sum().item()
        total += labels.numel()
        per_class_total += torch.bincount(labels.cpu(), minlength=num_classes).float()
        per_class_correct += torch.bincount(labels[hit1].cpu(), minlength=num_classes).float()
    model.train()
    return correct1 / total, correct5 / total, (per_class_correct / per_class_total).tolist()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--lr", type=float, default=3e-5)
    p.add_argument("--weight-decay", type=float, default=0.05)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--benchmark", action="store_true")
    p.add_argument("--smoke", action="store_true", help="quick end-to-end check on 64 images; writes to /tmp")
    p.add_argument("--push-to-hub", metavar="USER/REPO", help="upload the trained model to the Hugging Face Hub")
    args = p.parse_args()
    global OUT_DIR, CKPT
    if args.smoke:
        OUT_DIR, CKPT = Path("/tmp/food101-smoke/model"), Path("/tmp/food101-smoke/last.pt")
        args.epochs = 1
    # Imported here, not at the top, so DataLoader worker processes don't each load transformers (saves RAM)
    from transformers import ViTForImageClassification, ViTImageProcessor

    torch.manual_seed(42)
    device = get_device()
    print(f"Using device: {device}", flush=True)

    processor = ViTImageProcessor.from_pretrained(BASE_MODEL)
    norm = transforms.Normalize(mean=processor.image_mean, std=processor.image_std)
    # Light augmentation for training; test images are resized exactly like the API does at inference
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.6, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(), norm,
    ])
    test_tf = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor(), norm])

    train_ds = datasets.ImageFolder(DATA_DIR / "train", transform=train_tf)
    test_ds = datasets.ImageFolder(DATA_DIR / "test", transform=test_tf)
    classes = train_ds.classes
    assert classes == test_ds.classes and len(classes) == 101
    if args.smoke:
        from torch.utils.data import Subset
        train_ds = Subset(train_ds, torch.randperm(len(train_ds))[:64].tolist())
        test_ds = Subset(test_ds, torch.randperm(len(test_ds))[:64].tolist())
    print(f"Train images: {len(train_ds)}  Test images: {len(test_ds)}", flush=True)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, drop_last=True,
                              num_workers=args.workers, persistent_workers=args.workers > 0)
    test_loader = DataLoader(test_ds, batch_size=32, shuffle=False, num_workers=args.workers)

    model = ViTForImageClassification.from_pretrained(
        BASE_MODEL,
        id2label=dict(enumerate(classes)),
        label2id={c: i for i, c in enumerate(classes)},
        ignore_mismatched_sizes=True,  # replace the 1000-class ImageNet head with a 101-class head
    ).to(device)

    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    steps_per_epoch = len(train_loader)
    total_steps = steps_per_epoch * args.epochs
    warmup = int(0.05 * total_steps)
    # linear warm-up, then cosine decay to zero
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer,
        lambda s: (s + 1) / warmup if s < warmup else 0.5 * (1 + math.cos(math.pi * (s - warmup) / max(1, total_steps - warmup))),
    )

    start_epoch, history = 0, []
    if CKPT.exists() and not args.benchmark:
        ck = torch.load(CKPT, map_location="cpu", weights_only=False)
        model.load_state_dict(ck["model"])
        optimizer.load_state_dict(ck["optimizer"])
        scheduler.load_state_dict(ck["scheduler"])
        start_epoch, history = ck["epoch"], ck["history"]
        print(f"Resuming after epoch {start_epoch}", flush=True)

    # Mixed precision on NVIDIA GPUs (e.g. Colab T4): ~2x faster, half the memory
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    model.train()
    t_start = time.time()
    for epoch in range(start_epoch, args.epochs):
        running, t0 = 0.0, time.time()
        for step, (images, labels) in enumerate(train_loader, 1):
            images, labels = images.to(device), labels.to(device)
            with torch.autocast(device.type, dtype=torch.float16, enabled=use_amp):
                loss = criterion(model(pixel_values=images).logits.float(), labels)
            optimizer.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            running += loss.item()

            if args.benchmark and step == 30:
                rate = 30 * args.batch_size / (time.time() - t0)
                print(f"BENCHMARK: {rate:.1f} img/s -> ~{len(train_ds) / rate / 60:.0f} min per epoch", flush=True)
                return
            if step % 200 == 0:
                rate = step * args.batch_size / (time.time() - t0)
                eta = (steps_per_epoch - step) * args.batch_size / rate / 60
                print(f"epoch {epoch + 1} step {step}/{steps_per_epoch} loss {running / 200:.3f} "
                      f"{rate:.0f} img/s, epoch ETA {eta:.0f} min", flush=True)
                running = 0.0

        top1, top5, per_class = evaluate(model, test_loader, device, len(classes))
        history.append({"epoch": epoch + 1, "test_top1": top1, "test_top5": top5,
                        "minutes": round((time.time() - t0) / 60, 1)})
        print(f"== Epoch {epoch + 1}: test top-1 {top1:.2%}, top-5 {top5:.2%}", flush=True)
        CKPT.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                    "scheduler": scheduler.state_dict(), "epoch": epoch + 1, "history": history}, CKPT)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(OUT_DIR)
    processor.save_pretrained(OUT_DIR)
    per_class_acc = dict(zip(classes, per_class))
    ranked = sorted(per_class_acc.items(), key=lambda kv: kv[1])
    metrics = {
        "dataset": "Food-101 (official split: 75,750 train / 25,250 test)",
        "base_model": BASE_MODEL,
        "test_top1_accuracy": top1,
        "test_top5_accuracy": top5,
        "epochs": args.epochs, "batch_size": args.batch_size, "lr": args.lr,
        "optimizer": "AdamW", "weight_decay": args.weight_decay,
        "schedule": "5% linear warm-up + cosine decay", "label_smoothing": 0.1,
        "augmentation": "RandomResizedCrop(224, scale 0.6-1.0) + horizontal flip",
        "device": str(device),
        "history": history,
        "hardest_classes": ranked[:5], "easiest_classes": ranked[-5:],
        "per_class_top1": per_class_acc,
    }
    (OUT_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2))
    if args.push_to_hub:
        model.push_to_hub(args.push_to_hub)
        processor.push_to_hub(args.push_to_hub)
        from huggingface_hub import upload_file
        upload_file(path_or_fileobj=str(OUT_DIR / "metrics.json"), path_in_repo="metrics.json", repo_id=args.push_to_hub)
        print(f"Uploaded to https://huggingface.co/{args.push_to_hub}", flush=True)
    print(f"Saved model + metrics to {OUT_DIR} (total {(time.time() - t_start) / 60:.0f} min)", flush=True)


if __name__ == "__main__":
    main()
