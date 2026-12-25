# MLflow at http://127.0.0.1:5050 with every stored explainer trace, also while a run is in progress
mlflow:
    #!/usr/bin/env bash
    set -uo pipefail
    set -m
    port=5050
    if (exec 3<>/dev/tcp/127.0.0.1/$port) 2>/dev/null; then
        echo "port $port is already in use; stop that server first" >&2
        exit 1
    fi
    mkdir -p data/mlflow data/explain/traces
    pids=()
    stop() {
        trap '' INT TERM
        local pid
        for pid in "${pids[@]}"; do kill -TERM -- "-$pid" 2>/dev/null; done
        for _ in 1 2 3 4 5 6 7 8 9 10; do
            local alive=0
            for pid in "${pids[@]}"; do kill -0 -- "-$pid" 2>/dev/null && alive=1; done
            [ $alive = 0 ] && return
            sleep 0.5
        done
        for pid in "${pids[@]}"; do kill -KILL -- "-$pid" 2>/dev/null; done
    }
    trap stop EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    MLFLOW_DISABLE_TELEMETRY=true uvx --python 3.12 mlflow@3.19.0 server --host 127.0.0.1 --port $port --backend-store-uri sqlite:///data/mlflow/mlflow.db --artifacts-destination data/mlflow/artifacts &
    server=$!
    pids+=("$server")
    for _ in $(seq 240); do
        curl -sf "http://127.0.0.1:$port/health" >/dev/null && break
        if ! kill -0 "$server" 2>/dev/null; then
            echo "the MLflow server exited before it was ready" >&2
            exit 1
        fi
        sleep 0.5
    done
    if ! curl -sf "http://127.0.0.1:$port/health" >/dev/null; then
        echo "the MLflow server did not become ready" >&2
        exit 1
    fi
    # FSEvents sends no event for appends to a file that stays open
    WATCHFILES_FORCE_POLLING=true uvx watchfiles@1.3.0 "uv run python -m scripts.mlflow_convert http://127.0.0.1:$port" data/explain/traces &
    watcher=$!
    pids+=("$watcher")
    while kill -0 "$server" 2>/dev/null && kill -0 "$watcher" 2>/dev/null; do
        sleep 1
    done
    echo "the MLflow server or the trace watcher exited" >&2
    exit 1

# Explain the moves of config/evaluation.json as the MLflow run NAME (needs `just mlflow`)
evaluate NAME *ARGS:
    uv run --group evaluation python -m scripts.evaluate "{{NAME}}" {{ARGS}}
