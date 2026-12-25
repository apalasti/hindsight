# MLflow at http://127.0.0.1:5050 with every stored explainer trace, also while a run is in progress
mlflow:
    #!/usr/bin/env bash
    set -euo pipefail
    url=http://127.0.0.1:5050
    if curl -s "$url" >/dev/null; then echo "port 5050 is already in use" >&2; exit 1; fi
    mkdir -p data/mlflow data/explain/traces
    trap 'trap - TERM; kill 0' EXIT
    trap 'exit 130' INT TERM
    MLFLOW_DISABLE_TELEMETRY=true uvx --python 3.12 mlflow@3.19.0 server --host 127.0.0.1 --port 5050 --backend-store-uri sqlite:///data/mlflow/mlflow.db --artifacts-destination data/mlflow/artifacts &
    curl -sf --retry 120 --retry-delay 1 --retry-connrefused "$url/health" >/dev/null
    # FSEvents sends no event for appends to a file that stays open
    WATCHFILES_FORCE_POLLING=true uvx watchfiles@1.3.0 "uv run python -m scripts.mlflow_convert $url" data/explain/traces

# Explain the moves of config/evaluation.json as the MLflow run NAME (needs `just mlflow`)
evaluate NAME *ARGS:
    uv run --group evaluation python -m scripts.evaluate "{{NAME}}" {{ARGS}}
