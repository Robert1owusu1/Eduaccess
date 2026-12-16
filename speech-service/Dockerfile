# EduAccess speech service — CPU image.
# For a GPU host, change TORCH_INDEX to https://download.pytorch.org/whl/cu124
# and set EDUACCESS_DEVICE=cuda.
FROM python:3.12-slim AS base

ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
ARG PRELOAD_MODEL=openai/whisper-small

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf \
    EDUACCESS_ADAPTER_DIR=/var/lib/eduaccess/adapters

WORKDIR /srv
RUN pip install --index-url ${TORCH_INDEX} "torch>=2.3"
COPY pyproject.toml ./
COPY app ./app
RUN pip install ".[ml]"

# Bake the base model into the image so cold starts don't download 1 GB.
RUN if [ -n "${PRELOAD_MODEL}" ]; then \
      python -c "from transformers import WhisperProcessor, WhisperForConditionalGeneration as W; \
                 WhisperProcessor.from_pretrained('${PRELOAD_MODEL}'); W.from_pretrained('${PRELOAD_MODEL}')"; \
    fi

RUN useradd --system --uid 10001 eduaccess \
 && mkdir -p /var/lib/eduaccess/adapters \
 && chown -R eduaccess /var/lib/eduaccess /opt/hf
USER eduaccess

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=120s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/readyz').status==200 else 1)"
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
