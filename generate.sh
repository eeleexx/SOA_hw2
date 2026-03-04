#!/usr/bin/env bash
# Code generation script: produces Pydantic models from openapi.yaml
# Run once before starting the application.
set -e

OPENAPI_SRC="src/main/resources/openapi/openapi.yaml"
OUTPUT_DIR="app/generated"

mkdir -p "$OUTPUT_DIR"

datamodel-codegen \
  --input "$OPENAPI_SRC" \
  --input-file-type openapi \
  --output "$OUTPUT_DIR/models.py" \
  --output-model-type pydantic_v2.BaseModel \
  --use-annotated \
  --use-field-description \
  --snake-case-field \
  --target-python-version 3.11

echo "Code generation complete: $OUTPUT_DIR/models.py"
