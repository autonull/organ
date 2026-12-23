# Optional Docker image for OrganForge (README §19, §21; TODO M7-3).
#
# Build:
#   docker build -t organforge .
# Run (one-command offline CPU verify of the finish-line artifact):
#   docker run --rm organforge
#
# Multi-stage not needed: the verifier is pure stdlib/CPU, and the package
# pulls zero training deps at import time.

FROM python:3-slim

WORKDIR /app

COPY . /app

RUN pip install --no-cache-dir --no-input . \
 && python tools/seal_finish_line.py --out /app/tests/fixtures/finish_line.db

CMD ["organforge", "verify", "/app/tests/fixtures/finish_line.db"]
