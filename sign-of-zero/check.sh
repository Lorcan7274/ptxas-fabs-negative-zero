#!/usr/bin/env bash
# Assemble repro.ptx with each ptxas, architecture and -O level and inspect the SASS. No GPU needed.
#
# The kernel picks 2.0 or -0.0 and takes the absolute value.
#   PASS  an absolute value is taken (an |R| operand or a 0x7fffffff mask), or the select holds +0.0
#   FAIL  the select holds -0.0 (-RZ or 0x80000000) and nothing takes its absolute value
#   ?     any other shape. On sm_50 to sm_62 the zero comes from a constant bank that this script
#         does not decode, so those rows are ? at -O1 and above.
# This is inspection only and the rule only knows repro.ptx. run.py runs the same builds on a GPU.
#
# usage: ./check.sh [ptxas ...]
#   default: ptxas in PATH, /opt/cuda/bin/ptxas, and every ~/ptxas-versions/**/ptxas
# env: PTX (default repro.ptx), ARCHS, OLEVELS, NVDISASM, NVDISASM12 (a 12.x nvdisasm: the 13.x one
#      cannot read cubins for sm_72 and older; default is the newest one under ~/ptxas-versions)
# exit status: 0 all PASS, 1 a FAIL, 2 nothing could be checked or a row is ?
set -u
here=$(cd "$(dirname "$0")" && pwd)
PTX=${PTX:-$here/repro.ptx}
ARCHS=${ARCHS:-"sm_50 sm_52 sm_53 sm_60 sm_61 sm_62 sm_70 sm_72 sm_75 sm_80 sm_86 sm_87 sm_88 sm_89 sm_90 sm_100 sm_101 sm_103 sm_107 sm_110 sm_120 sm_121"}
OLEVELS=${OLEVELS:-"0 1 2 3"}
NVDISASM=${NVDISASM:-$(command -v nvdisasm || echo /opt/cuda/bin/nvdisasm)}
[ -r "$PTX" ] || { echo "check.sh: cannot read $PTX" >&2; exit 2; }
"$NVDISASM" --version >/dev/null 2>&1 || { echo "check.sh: nvdisasm not found (set NVDISASM)" >&2; exit 2; }
NVDISASM12=${NVDISASM12:-$(find "$HOME/ptxas-versions" -name nvdisasm -path '*12.*' -type f 2>/dev/null | sort -V | tail -1)}

if [ $# -gt 0 ]; then list=("$@"); else
    list=()
    for c in "$(command -v ptxas)" /opt/cuda/bin/ptxas $(find "$HOME/ptxas-versions" -path '*/nvidia/*/bin/ptxas' 2>/dev/null); do
        [ -x "$c" ] && list+=("$c")
    done
fi
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
rows=$(for p in "${list[@]}"; do v=$("$p" --version 2>/dev/null | grep -oE 'V[0-9]+\.[0-9]+\.[0-9]+' | head -1); [ -n "$v" ] && echo "$v $p"; done | sort -uV -k1,1)
[ -n "$rows" ] || { echo "check.sh: no working ptxas found" >&2; exit 2; }

fail=0; unknown=0; built=0
wantneg=0; grep -q "expect:.*zero=80000000" "$PTX" && wantneg=1
echo "| ptxas | arch |$(for o in $OLEVELS; do printf ' -O%s |' "$o"; done)"
echo "|---|---|$(for o in $OLEVELS; do printf '%s' '---|'; done)"
while read -r ver p; do
    for arch in $ARCHS; do
        line="| $ver | $arch |"; any=0
        for o in $OLEVELS; do
            ok=0
            for pv in 7.8 8.6 8.7 8.8 9.0 9.4; do   # the newest architectures need a newer PTX version
                sed -e "s/^\.version .*/.version $pv/" -e "s/^\.target .*/.target $arch/" "$PTX" > "$tmp/k.ptx"
                "$p" -arch="$arch" -O"$o" "$tmp/k.ptx" -o "$tmp/k.cubin" 2>/dev/null && { ok=1; break; }
            done
            if [ $ok = 0 ]; then line="$line n/a |"; continue; fi
            any=1; built=1
            nd=$NVDISASM; case $ver in V12.*) [ -n "$NVDISASM12" ] && nd=$NVDISASM12;; esac
            sass=$("$nd" -c "$tmp/k.cubin" 2>/dev/null)
            sel=$(echo "$sass" | grep -oE '\bF?SEL [^;]*' | head -1)
            if [ $wantneg = 1 ]; then   # the PTX asks for -0.0 (select.ptx): judge the select itself
                if echo "$sass" | grep -qE 'I2FP|FSET\.BF|\bSEL R[0-9]+, RZ, 0x[0-9a-f]+'; then v="FAIL (integer select, stores +0.0)"; fail=1
                elif echo "$sel" | grep -qE -- '-RZ|0x80000000'; then v="PASS (stores -0.0)"
                else v="?"; unknown=1; fi
            elif echo "$sass" | grep -qE '\|R[0-9]+\||0x7fffffff'; then v="PASS (abs kept)"
            elif [ -z "$sel" ]; then v="?"; unknown=1
            elif echo "$sel" | grep -qE -- '-RZ|0x80000000'; then v="FAIL (stores -0.0)"; fail=1
            elif echo "$sel" | grep -qE 'c\[0x'; then v="?"; unknown=1
            else v="PASS (folded to +0.0)"; fi
            line="$line $v |"
        done
        [ $any = 1 ] && echo "$line"
    done
done <<< "$rows"
[ $built = 1 ] || { echo "check.sh: no build succeeded" >&2; exit 2; }
[ $fail = 1 ] && exit 1
[ $unknown = 1 ] && exit 2
exit 0
