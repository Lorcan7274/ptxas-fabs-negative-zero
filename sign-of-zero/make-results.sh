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
    echo "architecture. \`?\` marks sm_50 to sm_62 at -O1 and above, where the zero comes from a constant bank that the"
    echo "script does not decode. \`run.py\` ran the $ARCH rows on a GPU (see \`gpu.md\`)."; echo
    ./check.sh $PTXAS
} > results/coverage.md

{
    echo "# GPU results"; echo
    echo "$gpu ($ARCH). Other architectures were not run; see \`coverage.md\` for what their SASS shows."; echo
    echo "## repro.ptx with every ptxas release"; echo; echo '```'
    echo "\$ python3 run.py --ptxas <each release>"; python3 run.py --arch "$ARCH" $PARGS; echo '```'; echo
    echo "Five separate runs of \`python3 run.py --runs 1 --verbose\`, values stored for flag = 0 at -O1, -O2, -O3 and by the"
    echo "driver JIT in each run:"; echo; echo '```'
    for i in 1 2 3 4 5; do python3 run.py --arch "$ARCH" --runs 1 --verbose | grep -oE 'got [0-9a-f]+' | tr '\n' ' '; echo; done
    echo '```'; echo
    echo "## select.ptx (the second fold) with every ptxas release"; echo; echo '```'
    echo "\$ python3 run.py --ptx select.ptx --ptxas <each release>"; python3 run.py --arch "$ARCH" --ptx select.ptx $PARGS; echo '```'; echo
    echo "## repro.cu"; echo; echo '```'
    for fl in "" "-Xptxas -O0"; do
        nvcc $fl -arch="$ARCH" repro.cu -o "$tmp/r" && { echo "\$ nvcc ${fl:+$fl }-arch=$ARCH repro.cu -o repro && ./repro"; "$tmp/r"; echo; }
    done
    echo '```'; echo
    echo "## nvcc flags"; echo
    echo "\`repro.cu\` built with each flag:"; echo
    echo "| nvcc flags | result |"; echo "|---|---|"
    for fl in "" "-O0" "-O1" "-O2" "-O3" "-Xptxas -O1" "-Xptxas -O2" "-Xptxas -O3" "--use_fast_math" "-Xptxas -O0" "-G"; do
        nvcc $fl -arch="$ARCH" repro.cu -o "$tmp/r" 2>/dev/null && echo "| ${fl:-(none)} | $("$tmp/r" | tail -1) |"
    done
    echo
    echo "\`-G\` builds for debugging, and \`ptxas -g\` keeps the absolute value. I did not check what nvcc promises about the"
    echo "sign of zero under \`--use_fast_math\`, so that row may not count as the bug."; echo
    echo "## Checks on the scripts"; echo
    echo "Two controls in \`controls/\`, to show the scripts can tell right from wrong. \`control-pass.ptx\` is \`repro.ptx\` with"
    echo "the absolute value written as \`and.b32\` with 0x7fffffff, which ptxas keeps. \`control-fail.ptx\` is \`repro.ptx\` with"
    echo "the \`abs\` removed, so storing -0.0 is what the PTX asks for."; echo
    echo "| control | check.sh, $ARCH, -O0 to -O3 | run.py, inputs wrong at -O0, -O1, -O2, -O3, driver JIT |"; echo "|---|---|---|"
    for c in pass fail; do
        a=$(PTX=controls/control-$c.ptx ARCHS=$ARCH ./check.sh "$(command -v ptxas)" | tail -1 | cut -d'|' -f4- | sed 's/ |$//; s/ | /, /g; s/^ //')
        b=$(python3 run.py --arch "$ARCH" --ptx controls/control-$c.ptx | grep -oE '[0-9]+/[0-9]+' | tr '\n' ' ' | sed 's/ $//; s/ /, /g')
        echo "| control-$c | $a | $b |"
    done
} > results/gpu.md

{
    echo "# C++ source forms"; echo
    echo "\`forms.cu\` writes the pattern in different ways and tries two workarounds. Every form is its own kernel. The"
    echo "printed rows are for \`c == false\`, where the zero is selected. $gpu ($ARCH), $(nvcc --version | grep -oE 'V[0-9.]+')."; echo
    echo '```'
    for fl in "" "-Xptxas -O0"; do
        nvcc $fl -arch="$ARCH" forms.cu -o "$tmp/f" && { echo "\$ nvcc ${fl:+$fl }-arch=$ARCH forms.cu -o forms && ./forms"; "$tmp/f"; echo; }
    done
    echo '```'
} > results/forms.md
echo "wrote results/ for $ARCH"
