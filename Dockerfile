# Use official slim Python image
FROM python:3.11-slim

# Avoid prompts
ENV DEBIAN_FRONTEND=noninteractive

# Update & install dependencies (GTK, GObject, Cairo, etc.)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    gcc \
    libcairo2-dev \
    pkg-config \
    libgobject-2.0-0 \
    libglib2.0-0 \
    libcairo2 \
    libpango-1.0-0 \
    libgdk-pixbuf-xlib-2.0-0\
    libgtk-3-0 \
    python3-gi \
    fonts-dejavu-core \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Set work directory
WORKDIR /app

# Copy only requirements first (better caching)
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy rest of the app
COPY . .

# Expose a port (optional)
EXPOSE 8000

# Default command (update for your app)
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

