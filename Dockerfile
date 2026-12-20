# Backend image — works on Hugging Face Spaces (port 7860), Render, Railway, etc.
FROM python:3.11-slim
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 HF_HOME=/app/.cache PORT=7860
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
COPY frontend/src/allergens.json ./frontend/src/allergens.json
# Bake the model into the image so cold starts don't re-download it
RUN python -c "from transformers import ViTForImageClassification as M, ViTImageProcessor as P; P.from_pretrained('nateraw/food'); M.from_pretrained('nateraw/food')"
RUN chmod -R 777 /app/.cache
EXPOSE 7860
CMD uvicorn app.api:app --host 0.0.0.0 --port ${PORT}
