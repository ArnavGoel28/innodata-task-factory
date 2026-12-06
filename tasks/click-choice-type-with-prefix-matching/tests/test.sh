#!/bin/bash
# Harbor verifier entry point: grades the repo in /app and writes /logs/verifier/reward.txt.
cd /app
python /tests/grade.py
