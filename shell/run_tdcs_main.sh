#!/usr/bin/env bash
set -euo pipefail
port_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 -B "$port_root/scripts/tdpcs_v4.py" "$@"
