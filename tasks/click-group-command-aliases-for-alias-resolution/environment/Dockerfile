FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# The repository at the recorded base commit, unmodified.
RUN git init -q . \
    && git remote add origin https://github.com/pallets/click.git \
    && git fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && git checkout -q FETCH_HEAD \
    && git config user.email task@factory.local && git config user.name task-factory

RUN pip install --no-cache-dir -e . "pytest==8.4.2"
