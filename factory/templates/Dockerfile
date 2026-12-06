FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# The repository at the recorded base commit, unmodified.
RUN git init -q . \
    && git remote add origin {repo_url} \
    && git fetch -q --depth 1 origin {base_commit} \
    && git checkout -q FETCH_HEAD \
    && git config user.email task@factory.local && git config user.name task-factory

RUN pip install --no-cache-dir -e . "pytest==8.4.2"
