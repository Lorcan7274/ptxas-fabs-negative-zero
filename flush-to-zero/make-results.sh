#!/usr/bin/env bash
# Regenerate everything under results/ except environment.md. Needs the GPU, nvcc, nvdisasm, and the
# ptxas releases under ~/ptxas-versions (see results/environment.md). Takes a few minutes.
# usage: ./make-results.sh [arch]        default arch: sm_89
# env: CLANG, CLANG_ARGS (passed to frontends.py; default is clang in PATH)
set -u
cd "$(dirname "$0")"
ARCH=${1:-sm_89}
PTXAS=$(find "$HOME/ptxas-versions" -path '*/nvidia/*/bin/ptxas' 2>/dev/null | sort -V)
[ -n "$PTXAS" ] || PTXAS=$(command -v ptxas)
PARGS=$(for p in $PTXAS; do printf -- '--ptxas %s ' "$p"; done)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
gpu=$(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | head -1)
python3 run.py --arch "$ARCH" > /dev/null 2>&1; [ $? -le 1 ] || { echo "make-results.sh: run.py could not build or run on the GPU; nothing written" >&2; exit 2; }

python3 variants.py --arch "$ARCH" --write results/variants.md > /dev/null || { echo "make-results.sh: variants.py failed" >&2; exit 2; }
python3 frontends.py --arch "$ARCH" ${CLANG:+--clang "$CLANG"} ${CLANG_ARGS:+--clang-args "$CLANG_ARGS"} --write results/frontends.md > /dev/null

{
    echo "# Coverage"; echo
    echo "Output of \`./check.sh\` on \`repro.ptx\`: every ptxas release, architecture and -O level. This table comes from"
    echo "inspecting the SASS and nothing in it was run. A row is missing where a release does not support that"
    echo "architecture. \`run.py\` ran the $ARCH rows on a GPU (see \`gpu.md\`)."; echo
    ./check.sh $PTXAS
} > results/coverage.md

{
    echo "# GPU results"; echo
    echo "$gpu ($ARCH). Other architectures were not run; see \`coverage.md\` for what their SASS shows."; echo
    echo "## repro.ptx with every ptxas release"; echo; echo '```'
    echo "\$ python3 run.py --ptxas <each release>"; python3 run.py --arch "$ARCH" $PARGS; echo '```'; echo
    echo "Every wrong value, from \`python3 run.py --verbose\` with the system ptxas:"; echo; echo '```'
    python3 run.py --arch "$ARCH" --verbose; echo '```'; echo
    echo "Five more runs of \`python3 run.py --runs 1\`, inputs wrong at -O0, -O1, -O2, -O3 and with the driver JIT:"; echo; echo '```'
    for i in 1 2 3 4 5; do python3 run.py --arch "$ARCH" --runs 1 | grep -oE '[0-9]+/[0-9]+' | tr '\n' ' '; echo; done
    echo '```'; echo
    echo "## repro.cu"; echo; echo '```'
    for fl in "--ftz=true" "--ftz=true -Xptxas -O0" ""; do
        nvcc $fl -arch="$ARCH" repro.cu -o "$tmp/r" && { echo "\$ nvcc ${fl:+$fl }-arch=$ARCH repro.cu -o repro && ./repro"; "$tmp/r"; echo "exit status $?"; echo; }
    done
    echo '```'; echo
    echo "The last build has no flush-to-zero flag. Its two counts agree on every row, which is the control: without"
    echo "\`.ftz\` in the PTX there is nothing to lose."; echo
    echo "## nvcc flags"; echo
    echo "\`repro.cu\` built with each set of flags:"; echo
    echo "| nvcc flags | result |"; echo "|---|---|"
    for fl in "--ftz=true" "--ftz=true -O0" "--ftz=true -O1" "--ftz=true -O2" "--ftz=true -O3" "--use_fast_math" "--ftz=true -Xptxas -O1" \
              "--ftz=true -Xptxas -O2" "--ftz=true -Xptxas -O3" "--ftz=true -Xptxas -O0" "--ftz=true -G" "(none)" "--ftz=false"; do
        f=$fl; [ "$fl" = "(none)" ] && f=""
        nvcc $f -arch="$ARCH" repro.cu -o "$tmp/r" 2>/dev/null && echo "| $fl | $("$tmp/r" | tail -1) |"
    done
    echo
    echo "## Checks on the scripts"; echo
    echo "Two controls in \`controls/\`, to show the scripts can tell right from wrong. \`control-pass.ptx\` is \`repro.ptx\` with"
    echo "the select producing 34 or 33 directly, a shape ptxas compiles correctly. \`control-fail.ptx\` is \`repro.ptx\` with"
    echo "\`.ftz\` removed from the compare, so comparing the subnormal as itself is what the PTX asks for."; echo
    echo "| control | check.sh, $ARCH, -O0 to -O3 | run.py, inputs wrong at -O0, -O1, -O2, -O3, driver JIT |"; echo "|---|---|---|"
    for c in pass fail; do
        a=$(PTX=controls/control-$c.ptx ARCHS=$ARCH ./check.sh "$(command -v ptxas)" | tail -1 | cut -d'|' -f4- | sed 's/ |$//; s/ | /, /g; s/^ //')
        b=$(python3 run.py --arch "$ARCH" --ptx controls/control-$c.ptx | grep -oE '[0-9]+/[0-9]+' | tr '\n' ' ' | sed 's/ $//; s/ /, /g')
        echo "| control-$c | $a | $b |"
    done
} > results/gpu.md

{
    echo "# C++ source forms"; echo
    echo "\`forms.cu\` writes a guarded compare in different ways and tries three workarounds. Every form is its own kernel."
    echo "Each row prints six counts: three sets of values with every guard taken, then the same sets with some guards"
    echo "not taken. $gpu ($ARCH), nvcc $(nvcc --version | grep -oE 'V[0-9.]+')."; echo
    echo '```'
    for fl in "--ftz=true" "--ftz=true -Xptxas -O0"; do
        nvcc $fl -arch="$ARCH" forms.cu -o "$tmp/f" && { echo "\$ nvcc $fl -arch=$ARCH forms.cu -o forms && ./forms"; "$tmp/f"; echo; }
    done
    echo '```'
} > results/forms.md
echo "wrote results/ for $ARCH"
