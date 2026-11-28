#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
NC="$ROOT/ai/openspiel/native_cpp"
PYTHON="${PYTHON:-python}"
export PYTHONPATH="$NC:$ROOT/ai/openspiel${PYTHONPATH:+:$PYTHONPATH}"
cd "$NC"
"$PYTHON" smoke_task35_chance_semantics.py
"$PYTHON" smoke_task33_resurrection_promotion.py
"$PYTHON" smoke_task34_multiposition.py
