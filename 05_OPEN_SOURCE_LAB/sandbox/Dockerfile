# The base image is pinned to the Docker Official Image multi-platform index digest.
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    DOCLING_ARTIFACTS_PATH=/tmp/docling-artifacts

COPY out/requirements.lock /tmp/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.lock \
    && rm -f /tmp/requirements.lock

COPY 05_OPEN_SOURCE_LAB/sandbox/probe.py /opt/sach-troi-probe.py
USER 65532:65532
ENTRYPOINT ["python", "/opt/sach-troi-probe.py"]

COPY 05_OPEN_SOURCE_LAB/scripts/ingest_collection.py /opt/05_OPEN_SOURCE_LAB/scripts/ingest_collection.py
COPY 05_OPEN_SOURCE_LAB/tests/test_intake_quotas.py /opt/05_OPEN_SOURCE_LAB/tests/test_intake_quotas.py
COPY 05_OPEN_SOURCE_LAB/tests/test_intake_entrypoint.py /opt/05_OPEN_SOURCE_LAB/tests/test_intake_entrypoint.py
