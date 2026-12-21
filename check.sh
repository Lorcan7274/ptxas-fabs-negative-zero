#!/usr/bin/env bash
# Assemble repro.ptx with each ptxas, architecture and -O level and inspect the SASS. No GPU needed.
#
# The kernel picks 2.0 or -0.0 and takes the absolute value. In correct SASS that is an FSEL
# followed by an instruction with an |R| operand, or an FSEL that already holds +0.0.
#   PASS  an absolute value is taken, or the select does not hold -0.0
#   FAIL  the select holds -0.0 (-RZ) and nothing takes its absolute value, so -0.0 is stored
#   ?     the SASS has a shape this script does not know
# This is inspection only. run.py runs the same builds on a GPU.
#
# usage: ./check.sh [ptxas ...]
#   default: ptxas in PATH, /opt/cuda/bin/ptxas, and every ~/ptxas-versions/**/ptxas
# env: PTX (default repro.ptx), ARCHS, OLEVELS, NVDISASM
set -u
here=$(cd "$(dirname "$0")" && pwd)
PTX=${PTX:-$here/repro.ptx}
ARCHS=${ARCHS:-"sm_75 sm_80 sm_86 sm_89 sm_90 sm_100 sm_120"}
OLEVELS=${OLEVELS:-"0 1 2 3"}
NVDISASM=${NVDISASM:-$(command -v nvdisasm || echo /opt/cuda/bin/nvdisasm)}

# lowest PTX version each architecture accepts, so older ptxas releases are not rejected for it
minver() { case $1 in sm_75) echo 6.3;; sm_80) echo 7.0;; sm_86) echo 7.1;; sm_100) echo 8.6;; sm_120) echo 8.7;; *) echo 7.8;; esac; }

if [ $# -gt 0 ]; then list=("$@"); else
    list=()
    for c in "$(command -v ptxas)" /opt/cuda/bin/ptxas $(find "$HOME/ptxas-versions" -path '*/nvidia/*/bin/ptxas' 2>/dev/null); do
        [ -x "$c" ] && list+=("$c")
    done
fi
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
rows=$(for p in "${list[@]}"; do echo "$("$p" --version | grep -oE 'V[0-9]+\.[0-9]+\.[0-9]+' | head -1) $p"; done | sort -uV -k1,1)

fail=0
echo "| ptxas | arch |$(for o in $OLEVELS; do printf ' -O%s |' "$o"; done)"
echo "|---|---|$(for o in $OLEVELS; do printf '%s' '---|'; done)"
while read -r ver p; do
    [ -n "$ver" ] || continue
    for arch in $ARCHS; do
        sed -e "s/^\.version .*/.version $(minver "$arch")/" -e "s/^\.target .*/.target $arch/" "$PTX" > "$tmp/k.ptx"
        line="| $ver | $arch |"; any=0
        for o in $OLEVELS; do
            if ! "$p" -arch="$arch" -O"$o" "$tmp/k.ptx" -o "$tmp/k.cubin" 2>/dev/null; then line="$line n/a |"; continue; fi
            any=1
            sass=$("$NVDISASM" -c "$tmp/k.cubin" 2>/dev/null)
            sel=$(echo "$sass" | grep -oE '\bF?SEL [^;]*' | head -1)
            if echo "$sass" | grep -qE '\|R[0-9]+\|'; then v="PASS (abs kept)"
            elif [ -z "$sel" ]; then v="?"
            elif echo "$sel" | grep -qE -- '-RZ|0x80000000'; then v="FAIL (stores -0.0)"; fail=1
            else v="PASS (folded to +0.0)"; fi
            line="$line $v |"
        done
        [ $any = 1 ] && echo "$line"
    done
done <<< "$rows"
exit $fail
