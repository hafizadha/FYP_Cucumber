#!/usr/bin/env bash
# Keep run_demo's controller lifecycle and hardware flags.
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"
exec ./run_demo.sh "$@" split_mode:=true
