# Backend image (no PyTorch): FastAPI + ONNX Runtime serving the int8 ViT. Works on Render, Railway, Fly, etc.
FROM python:3.11-slim
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 HF_HOME=/app/.hf_cache PORT=7860
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
COPY frontend/src/allergens.json ./frontend/src/allergens.json
ARG HF_MODEL_ID=rjisgreat/allergensafe-vit-food101
ENV HF_MODEL_ID=${HF_MODEL_ID}
# Bake the model into the image so cold starts are fast
RUN python -c "from app.inference import FoodClassifier; FoodClassifier()"
EXPOSE 7860
CMD uvicorn app.api:app --host 0.0.0.0 --port ${PORT}
