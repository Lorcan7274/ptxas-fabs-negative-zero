#!/usr/bin/env bash
# Run every PTX file of a folder through ptxdiff.py with all ptxas releases and print the tables.
# A file NAME.ptx that has a NAME-ref.ptx beside it is compared with that reference, the others with their own -O0 build.
# usage: tools/run-all.sh FOLDER [ptxdiff options]
set -u
here=$(cd "$(dirname "$0")" && pwd); dir=$1; shift
for f in "$dir"/*.ptx; do
    case $f in *-ref.ptx) continue;; esac
    ref=${f%.ptx}-ref.ptx; inp=${f%.ptx}-inputs.txt
    python3 "$here/ptxdiff.py" "$f" --all --show 2 $([ -f "$ref" ] && echo --ref "$ref") $([ -f "$inp" ] && echo --inputs "$inp") "$@" | grep -v '^$'
done
