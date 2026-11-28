# Backend FastAPI (só CPU). Contexto de build: raiz do repositório
# (precisa do pyproject.toml e do uv.lock). Ver docker-compose.yml.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.0 /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_NO_CACHE=1 \
    # Pesos do bge-m3 (~2 GB) ficam num volume: baixados só no primeiro boot.
    HF_HOME=/cache/huggingface \
    RPA_DATA_DIR=/app/data

WORKDIR /app

# Dependências do uv.lock, trocando o torch CUDA (cu128, vários GB) pela build
# CPU da mesma versão. Os pacotes nvidia-*/cuda-*/triton só existem para o
# torch CUDA e ficam de fora.
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --extra retrieval --no-hashes --no-emit-project -o /tmp/req.txt \
    && TORCH_VERSION=$(grep -E "^torch==.*sys_platform == 'linux'" /tmp/req.txt | sed -E 's/^torch==([0-9.]+).*/\1/') \
    && grep -vE '^(torch|nvidia-|cuda-|triton)' /tmp/req.txt > /tmp/req-cpu.txt \
    && uv pip install --system "torch==${TORCH_VERSION}" --index-url https://download.pytorch.org/whl/cpu \
    && uv pip install --system -r /tmp/req-cpu.txt \
    && rm /tmp/req.txt /tmp/req-cpu.txt

COPY backend ./backend
COPY scripts ./scripts

EXPOSE 8000

# O provedor do LLM vem de --llm-provider (o compose passa a flag) ou de
# RPA_LLM_PROVIDER. Com anthropic e sem ANTHROPIC_API_KEY o boot falha.
CMD ["python", "backend/run.py", "--host", "0.0.0.0", "--port", "8000"]
