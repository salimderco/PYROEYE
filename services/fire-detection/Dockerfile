FROM python:3.11-slim

# OpenCV runtime deps (headless still needs libGL/glib for some wheels).
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Models are mounted/downloaded at runtime; keep the image lean.
CMD ["python", "main.py"]
