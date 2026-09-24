# Companion code for "Enterprise Knowledge for AI" in a container.
#   docker build -t ekai-book .
#   docker run --rm -it --env-file .env ekai-book
# or, with the Oxigraph server and the offline mock LLM, see docker-compose.yml.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app

# Optional: a Java runtime for the HermiT aside in Chapter 3
# (ch03_owl/hermit_aside.py, which also needs `pip install owlready2`).
# RUN apt-get update \
#     && apt-get install -y --no-install-recommends default-jre-headless \
#     && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first, so that editing chapter code does not reinstall them.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN pip install -e .

CMD ["bash"]
