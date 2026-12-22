#!/usr/bin/env bash
# Assemble repro.ptx with each ptxas, architecture and -O level and inspect the SASS. No GPU needed.
#
# The kernel has one float compare, written as setp.eq.ftz.f32. In the SASS that is an FSETP (FSET on
# sm_50 to sm_62).
#   PASS  every float compare carries .FTZ
#   FAIL  a float compare has no .FTZ, so a subnormal input is compared as itself, not as zero
#   ?     the SASS has no float compare, a shape this script does not know
# This is inspection only. run.py runs the same builds on a GPU.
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
            cmps=$("$nd" -c "$tmp/k.cubin" 2>/dev/null | grep -oE '\bFSETP?\.[A-Z.]+')
            if [ -z "$cmps" ]; then v="?"; unknown=1
            elif echo "$cmps" | grep -qv 'FTZ'; then v="FAIL ($(echo "$cmps" | grep -v FTZ | head -1))"; fail=1
            else v="PASS ($(echo "$cmps" | head -1))"; fi
            line="$line $v |"
        done
        [ $any = 1 ] && echo "$line"
    done
done <<< "$rows"
[ $built = 1 ] || { echo "check.sh: no build succeeded" >&2; exit 2; }
[ $fail = 1 ] && exit 1
[ $unknown = 1 ] && exit 2
exit 0
