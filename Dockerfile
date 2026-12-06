# ClickForge pipeline image. Judges: build, then run the CLI inside with
# GEMINI_API_KEY set and a mounted Docker socket for Harbor validation:
#   docker build -t clickforge .
#   docker run --rm -e GEMINI_API_KEY=$GEMINI_API_KEY \
#     -v /var/run/docker.sock:/var/run/docker.sock clickforge \
#     clickforge report
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git make \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /clickforge
COPY pyproject.toml ./
COPY clickforge ./clickforge
RUN pip install --no-cache-dir -e . \
    && pip install --no-cache-dir "harbor==0.25.*"

COPY README.md TECHNICAL.md Makefile ./
CMD ["clickforge", "report"]
