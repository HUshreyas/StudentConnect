#!/bin/bash
set -e

docker build -t studentconnect:latest . || { echo "Build failed"; exit 1; }
echo "Build OK"; docker images studentconnect

docker rm -f studentconnect 2>/dev/null || true
docker run -d --name studentconnect -p 5000:5000 \
  -v studentconnect_data:/app/data \
  -v studentconnect_uploads:/app/static/uploads \
  studentconnect:latest

echo "Running at http://localhost:5000"