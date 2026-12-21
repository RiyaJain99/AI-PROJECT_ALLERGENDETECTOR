"""Export the fine-tuned ViT to ONNX and quantize it to int8 for a small, PyTorch-free server.

    python scripts/export_onnx.py [model dir or HF id]   (default: rjisgreat/allergensafe-vit-food101)

Writes models/onnx/model.onnx (fp32, ~343 MB), models/onnx/model_quantized.onnx (int8, ~90 MB)
and models/onnx/labels.json. Then check accuracy with: python scripts/evaluate.py --onnx
"""
import json
import sys
from pathlib import Path

import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import ViTForImageClassification

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models" / "onnx"


class Logits(torch.nn.Module):  # return a plain tensor so the ONNX graph has one clean output
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, pixel_values):
        return self.model(pixel_values=pixel_values).logits


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else "rjisgreat/allergensafe-vit-food101"
    model = ViTForImageClassification.from_pretrained(source, attn_implementation="eager").eval()
    OUT.mkdir(parents=True, exist_ok=True)
    fp32, int8 = OUT / "model.onnx", OUT / "model_quantized.onnx"

    torch.onnx.export(
        Logits(model), (torch.randn(1, 3, 224, 224),), str(fp32),
        input_names=["pixel_values"], output_names=["logits"],
        dynamic_axes={"pixel_values": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17, dynamo=False, external_data=False,
    )
    # Dynamic int8 quantization of the weights (MatMul/Gemm): ~4x smaller, faster on CPU
    quantize_dynamic(str(fp32), str(int8), weight_type=QuantType.QInt8)

    labels = [model.config.id2label[i] for i in range(model.config.num_labels)]
    (OUT / "labels.json").write_text(json.dumps(labels))
    for f in (fp32, int8):
        print(f"{f.name}: {f.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
