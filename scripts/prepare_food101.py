"""Download Food-101 from the Hugging Face Hub and unpack it to data/food-101/{train,test}/<class>/*.jpg.

The official split is 750 train / 250 test images per class (75,750 / 25,250 total).
Parquet shards are deleted after unpacking to save disk space.
"""
import io
import os
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download, HfApi

REPO = "ethz/food101"
OUT = Path(__file__).resolve().parent.parent / "data" / "food-101"
SPLITS = {"train": "train", "validation": "test"}  # HF calls the official test split "validation"


def label_names():
    import json
    import re
    readme = Path(hf_hub_download(REPO, "README.md", repo_type="dataset")).read_text()
    # names are listed under class_label: names: '0': apple_pie ...
    return re.findall(r"'\d+': (\S+)", readme)


def main():
    names = label_names()
    assert len(names) == 101, len(names)
    files = [f.path for f in HfApi().list_repo_tree(REPO, repo_type="dataset", path_in_repo="data")]
    for hf_split, local in SPLITS.items():
        shards = sorted(f for f in files if os.path.basename(f).startswith(hf_split))
        for shard in shards:
            print(f"Downloading {shard} ...", flush=True)
            path = hf_hub_download(REPO, shard, repo_type="dataset")
            table = pq.ParquetFile(path)
            n = 0
            for batch in table.iter_batches(batch_size=500, columns=["image", "label"]):
                for img, label in zip(batch.column("image").to_pylist(), batch.column("label").to_pylist()):
                    d = OUT / local / names[label]
                    d.mkdir(parents=True, exist_ok=True)
                    name = Path(img.get("path") or f"{shard}-{n}.jpg").name
                    (d / name).write_bytes(img["bytes"])
                    n += 1
            print(f"  wrote {n} images", flush=True)
            os.remove(os.path.realpath(path))  # free disk: drop the cached shard
    for local in SPLITS.values():
        count = sum(1 for _ in (OUT / local).rglob("*.jpg"))
        print(f"{local}: {count} images")


if __name__ == "__main__":
    main()
