#!/bin/sh --
set -eu

case $0 in
    /*) runner=$0 ;;
    *) runner=./$0 ;;
esac
if ! python_bin=$(command -v "${PYTHON:-python3}"); then
    echo "FAIL: requested Python interpreter is unavailable" >&2
    exit 1
fi
exec "$python_bin" -B "${runner%/*}/verify.py"
