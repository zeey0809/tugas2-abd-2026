FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# HuggingFace Spaces menjalankan container sebagai user ID 1000
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH
WORKDIR $HOME/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user . .

# Unduh dataset hasil pipeline (src/extract.py) dari HuggingFace Datasets
ARG DATA_URL=https://huggingface.co/datasets/nurul2604/cuaca-indonesia/resolve/main/cuaca_indonesia.parquet
RUN mkdir -p data && curl -L --fail -o data/cuaca_indonesia.parquet "$DATA_URL"

EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]