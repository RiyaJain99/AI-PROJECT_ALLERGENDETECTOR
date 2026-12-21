# Backend image — works on Hugging Face Spaces (port 7860), Render, Railway, etc.
FROM python:3.11-slim
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 HF_HOME=/app/.cache PORT=7860
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
COPY frontend/src/allergens.json ./frontend/src/allergens.json
# Model to serve: set HF_MODEL_ID as a Space variable (it is passed in as a build arg),
# to serve a different model. It is baked into the image so cold starts are fast.
ARG HF_MODEL_ID=rjisgreat/allergensafe-vit-food101
ENV HF_MODEL_ID=${HF_MODEL_ID}
RUN python -c "import os; from transformers import ViTForImageClassification as M, ViTImageProcessor as P; m=os.environ['HF_MODEL_ID']; P.from_pretrained(m); M.from_pretrained(m)"
RUN chmod -R 777 /app/.cache
EXPOSE 7860
CMD uvicorn app.api:app --host 0.0.0.0 --port ${PORT}
