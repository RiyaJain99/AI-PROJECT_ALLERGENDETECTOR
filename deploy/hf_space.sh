#!/usr/bin/env bash
# Push the backend to a Hugging Face Docker Space.
# Usage: deploy/hf_space.sh <hf-username>/<space-name>
# First: create the Space (SDK: Docker) at https://huggingface.co/new-space
# and have a write token ready (git will ask for it as the password).
set -euo pipefail
SPACE="${1:?usage: $0 <user>/<space>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
git clone "https://huggingface.co/spaces/$SPACE" "$TMP"
mkdir -p "$TMP/app" "$TMP/frontend/src"
cp "$ROOT/Dockerfile" "$ROOT/.dockerignore" "$ROOT/requirements.txt" "$TMP/"
cp "$ROOT/app/api.py" "$TMP/app/"
cp "$ROOT/frontend/src/allergens.json" "$TMP/frontend/src/"
cat > "$TMP/README.md" <<MD
---
title: AllergenSafe API
emoji: 🥗
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
---
Backend for AllergenSafe. POST an image to \`/predict/\`.
MD
cd "$TMP" && git add -A && git commit -m "Deploy AllergenSafe API" && git push
echo "Done. API: https://$(echo "$SPACE" | tr '/' '-' | tr '[:upper:]_' '[:lower:]-').hf.space"
