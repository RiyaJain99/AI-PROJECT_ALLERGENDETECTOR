# 🥗 AllergenSafe — AI Food Allergen Detector

<p align="center">
  <img src="https://readme-typing-svg.herokuapp.com?font=Orbitron&size=28&duration=3000&color=00F7FF&center=true&vCenter=true&width=700&lines=AI+Powered+Food+Safety;Detect+Allergens+in+Seconds;Vision+Transformer+Based+System" />
</p>

---

<p align="center">
  <img src="https://img.shields.io/badge/AI-Vision%20Transformer-blueviolet?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Backend-FastAPI-green?style=for-the-badge&logo=fastapi" />
  <img src="https://img.shields.io/badge/Frontend-React-blue?style=for-the-badge&logo=react" />
  <img src="https://img.shields.io/badge/ML-PyTorch-orange?style=for-the-badge&logo=pytorch" />
  <img src="https://img.shields.io/badge/Models-Hugging%20Face-yellow?style=for-the-badge&logo=huggingface" />
</p>

<p align="center">
  <a href="https://allergensafe.vercel.app/"><img src="https://img.shields.io/badge/🚀%20Live%20Demo-allergensafe.vercel.app-00C853?style=for-the-badge" /></a>
  <img src="https://img.shields.io/badge/Food--101%20accuracy-89.94%25%20top--1%20%7C%2098.27%25%20top--5-informational?style=for-the-badge" />
</p>

> 🌐 **Live demo:** https://allergensafe.vercel.app (API on Render's free tier: the first scan after ~15 min idle takes ~1 min while the server wakes up)

---

## 🧠 What is AllergenSafe?

For people with food allergies, eating out is stressful: you can't tell what's in a dish just by looking at it.

**AllergenSafe** gives a quick first check from a photo:

1. 📸 Upload a photo of a dish
2. 🧠 A fine-tuned **Vision Transformer (ViT)** identifies the dish and its confidence
3. ⚠️ The app looks up the dish in an allergen database and **warns you automatically** if it contains any allergen saved in your profile; you can also check one specific allergen. The top 3 candidate dishes are shown with their allergens

> ⚠️ AllergenSafe recognises the **dish**, not the exact recipe. It is an early-warning tool, **not medical advice**. Always confirm ingredients with the restaurant, especially for severe allergies.

---

## 🎥 System Flow

```text
📸 Image upload (React)
        │
        ▼
🚀 FastAPI  /predict/
        │
        ▼
🖼 Preprocess: resize to 224×224, normalise
        │
        ▼
🧠 Vision Transformer (fine-tuned on Food-101)
        │
        ▼
🍽 Top prediction + confidence (softmax)
        │
        ▼
⚠️ Allergen lookup (allergens.json) for the selected allergen
        │
        ▼
📊 Result card + scan history
```

---

## ✨ Key Features

### 🔍 AI recognition
- 📸 Image-based food recognition across **101 dishes**
- 🧠 Vision Transformer fine-tuned from a pretrained Google model
- 📈 Confidence score plus the **top 3 predictions**, each with its allergens

### ⚠️ Allergen check
- 🥜 Covers **9 major allergens**: dairy, egg, fish, gluten, mustard, nuts, sesame, shellfish, soy
- 📚 Curated database of **100 dishes** with their typical ingredients and allergens
- 🔎 Checks the specific allergen the user selects, and lists all allergens for the dish
- ❔ Dishes with no allergen data return a clear **"no data"** result instead of a false "safe"
- 🚨 **Personal allergen profile**: every scan is checked against your saved allergies automatically
- 📄 Export a scan as a JSON report

### 🎨 Interface
- 🗂 Scan history with search and Safe / Risk filters, saved in the browser
- 📊 Summary counts of safe scans and scans with allergens detected

---

## 🧪 Model & Training

### Results (official Food-101 test split, 25,250 images)

| Metric | Score |
|--------|-------|
| **Top-1 accuracy** | **89.94%** |
| **Top-5 accuracy** | **98.27%** |
| After epoch 1 | 88.27% top-1 / 97.85% top-5 |
| Deployed int8 ONNX model | 89.79% top-1 / 98.22% top-5 (−0.15 pts after 4× compression) |

- Hardest dishes (top-1): steak 64%, pork chop 73%, apple pie 74%, bread pudding 74%, foie gras 75%. These are visually similar to other meat and dessert classes.
- Easiest dishes: edamame 100%, macarons 99%, hot and sour soup 98%, oysters 98%, takoyaki 98%.
- Trained model: [huggingface.co/rjisgreat/allergensafe-vit-food101](https://huggingface.co/rjisgreat/allergensafe-vit-food101) (includes `metrics.json`). Two independent training runs gave 89.95% and 89.94% top-1.

### Training setup

| Item | Detail |
|------|--------|
| Base model | `google/vit-base-patch16-224` (ViT-Base/16, ImageNet-21k pretrained, ImageNet-1k fine-tuned) |
| Dataset | Food-101: 101 dishes, 750 train + 250 test images each |
| Approach | Transfer learning: replaced the 1000-class head with a 101-class head and fine-tuned the full network |
| Augmentation | RandomResizedCrop (224, scale 0.6–1.0) + horizontal flip |
| Optimiser | AdamW, learning rate 5e-5, weight decay 0.05, 5% linear warm-up + cosine decay |
| Loss | Cross-entropy with label smoothing 0.1 |
| Batch size / epochs | 32 / 2 |
| Hardware | Google Colab T4 GPU, mixed precision (fp16), ~14.5 min per epoch |
| Output | 101-class softmax → top-3 dishes + confidence |

Reproduce: open `notebooks/train_colab.ipynb` in Colab (T4 GPU), or run
`scripts/prepare_food101.py` then `scripts/train_food_detector.py`. Test metrics are written to `models/vit-food101/metrics.json`;
`scripts/evaluate.py` re-measures any saved model.

Training script: `scripts/train_food_detector.py`

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | React.js, Tailwind CSS, Material Symbols |
| Backend | FastAPI, Uvicorn, ONNX Runtime (int8), NumPy, Pillow |
| ML training | PyTorch, torchvision, Hugging Face Transformers, Google Colab (T4 GPU) |
| Data | Food-101; `allergens.json` (dish → ingredients → allergens) |
| Hosting | Vercel (frontend), Render (API), Hugging Face Hub (model) |

---

## 🚀 Run Locally

### ⚙️ Backend

```bash
git clone https://github.com/RiyaJain99/AI-PROJECT_ALLERGENDETECTOR.git
cd AI-PROJECT_ALLERGENDETECTOR

python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt   # server only; add requirements-train.txt to train/evaluate

uvicorn app.api:app --host 0.0.0.0 --port 8000
```

The model (~87 MB) downloads from the Hugging Face Hub on first start.
API: `http://127.0.0.1:8000` · Docs: `http://127.0.0.1:8000/docs`

### 🎨 Frontend

```bash
cd frontend
npm install
npm start
```

UI: `http://localhost:3000`

---

## ☁️ Deployment

**Model serving:** the fine-tuned ViT is exported to ONNX and dynamically quantized to int8 (`scripts/export_onnx.py`):
343 MB → 87 MB, no PyTorch at runtime. The API (`app/inference.py`, ONNX Runtime + NumPy) uses ~255 MB RAM and answers
in ~0.1 s per image on a laptop CPU, so it fits a free 512 MB instance. On Render's free tier (0.1 CPU, single
ONNX Runtime thread) a scan takes ~2 s. Quantization cost only 0.15 points of top-1 accuracy (89.94% → 89.79%,
measured on all 25,250 test images with `scripts/evaluate.py --onnx`).

**Backend → Render (free):** Render dashboard → **New → Blueprint** → select this repo. `render.yaml` installs
`requirements.txt`, downloads the ONNX model from [the Hub](https://huggingface.co/rjisgreat/allergensafe-vit-food101) at build
time and runs `uvicorn app.api:app`. Check `https://<service>.onrender.com/health`. Free instances sleep after 15 min idle;
the first request after that takes ~1 min.
A `Dockerfile` is included for Docker hosts (Railway, Fly.io, Cloud Run).

**Frontend → Vercel:** root directory `frontend`, environment variable
`REACT_APP_API_URL=https://<service>.onrender.com` (see `frontend/.env.example`), then redeploy.

Optional backend env vars: `HF_MODEL_ID` (model repo), `ONNX_FILE` (default `model_quantized.onnx`),
`ALLOWED_ORIGINS` (comma-separated CORS origins, default `*`).

---

## 📁 Project Structure

```text
AI-PROJECT_ALLERGENDETECTOR/
├── app/
│   ├── api.py                     # FastAPI: /predict/ (top-3 + allergens), /health
│   └── inference.py               # ONNX Runtime classifier + preprocessing (no PyTorch)
├── scripts/
│   ├── prepare_food101.py         # Download Food-101 (official 75,750 / 25,250 split)
│   ├── train_food_detector.py     # Fine-tune ViT, evaluate, save metrics.json
│   ├── evaluate.py                # Re-measure accuracy (PyTorch or --onnx)
│   ├── export_onnx.py             # Export + int8-quantize for serving
│   └── predict_food_item.py       # Command-line prediction
├── notebooks/train_colab.ipynb    # One-click training on a free Colab T4
├── frontend/                      # React app (Vercel)
│   └── src/allergens.json         # Allergen database (100 dishes, 9 allergens)
├── render.yaml · Dockerfile       # Backend deployment
├── requirements.txt               # Server
└── requirements-train.txt         # Training / evaluation / export
```

---

## 📊 Example Output

```text
Food:        Pasta Alfredo
Confidence:  94%
Checked for: Dairy  →  ⚠️ High Risk
All allergens in this dish: Dairy, Gluten
```

---

## ⚠️ Limitations

- Recognises the **dish**, not the exact recipe: restaurant versions may differ
- Hidden ingredients and cross-contamination **cannot** be seen in a photo
- Food-101 is mostly Western cuisine, so Indian dishes are not well covered yet
- One dish per photo; mixed plates (e.g. a thali) are not supported
- Accuracy drops on blurry or poorly lit photos

---

## 🔮 Future Enhancements

- 🇮🇳 Fine-tune on Indian dishes and expand the allergen database
- 👤 Saved allergy profile (multiple allergens checked at once)
- 🔢 Show top-3 predictions when confidence is low, and let the user confirm the dish
- 🧾 Scan menus / ingredient labels with OCR
- 🍱 Object detection for multiple dishes in one photo
- ☁️ Host the model API in the cloud for a fully online demo
- 📱 Mobile app

---

## 👩‍💻 Author

**Riya Jain**, B.Tech Computer Science (IoT), VIT Vellore
[GitHub](https://github.com/RiyaJain99) · [LinkedIn](https://www.linkedin.com/in/riya-jain-702b7b2b6/)

<p align="center"><i>"Food should be safe, not risky."</i></p>

<img width="100%" src="https://capsule-render.vercel.app/api?type=waving&color=0:00F7FF,100:007CF0&height=120&section=footer"/>
