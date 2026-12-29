#!/bin/bash
# Smoke-test the actual CellProfiler executable. No extra Python installation.
# Run from a writable directory: bash tools/check_app.sh [path/to/CellProfiler.app]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd -P)"
app="${1:-/Applications/CellProfiler.app}"
if [ -d "$app/Contents/MacOS" ]; then
    if ! name="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$app/Contents/Info.plist")"; then
        printf 'Cannot read CFBundleExecutable. Pass the executable path directly.\n' >&2
        exit 1
    fi
    # The CP 4.2.8 bundle can report either MacOS/cp or cp.
    name="${name#MacOS/}"
    case "$name" in
        ""|.|..|*/*) printf 'Unexpected CFBundleExecutable value. Pass the binary path directly.\n' >&2; exit 1 ;;
    esac
    exe="$app/Contents/MacOS/$name"
else
    exe="$app"
fi
if [ ! -f "$exe" ] || [ ! -x "$exe" ]; then
    printf 'CellProfiler executable not found. Supply the app path as the first argument.\n' >&2
    exit 1
fi
# The Images module excludes hidden path components, including ancestors.
# Preserve the usual location when possible. Check resolved paths too.
out=""
for base in "$PWD" "${TMPDIR:-/tmp}" /tmp; do
    physical="$(cd -P -- "$base" 2>/dev/null && pwd -P)" || continue
    case "$physical" in */.*) continue ;; esac
    if out="$(mktemp -d "$physical/IdentifyFibers-check.XXXXXX" 2>/dev/null)"; then break; fi
done
if [ -z "$out" ]; then
    printf 'No writable, visible directory for CellProfiler inputs.\n' >&2
    exit 1
fi
printf 'Results and logs: %s\n' "$out"
status=0
run_case() {
    local id="$1" image="$2" expected="$3" baseline="$4" feature="$5"
    local job="$out/$id" count digest
    mkdir -p "$job/input" "$job/output"
    cp "$root/$image" "$job/input/"
    if ! "$exe" -c -r "--plugins-directory=$root/active_plugins" \
        -p "$root/demo/Fiber$id.cppipe" -i "$job/input" -o "$job/output" \
        >"$job/cli.log" 2>&1; then
        printf '%s failed. Inspect %s/cli.log\n' "$id" "$job" >&2
        status=1
        return
    fi
    local table="$job/output/Fibers.csv"
    if [ ! -s "$table" ] || [ ! -s "$job/output/Image.csv" ] || ! head -n 1 "$table" | grep -Fq "$feature"; then
        printf '%s missing output. Inspect %s/cli.log\n' "$id" "$job" >&2
        status=1
        return
    fi
    count="$(awk 'NR>1 && NF {n++} END {print n+0}' "$table")"
    digest="$(shasum -a 256 "$table" | cut -d ' ' -f 1)"
    printf '%s: %s objects (reference %s)\nSHA-256 %s\n' "$id" "$count" "$expected" "$digest"
    if [ "$count" != "$expected" ]; then
        status=1
    elif [ "$digest" != "$baseline" ]; then
        printf 'Check the measurements. CSV bytes differ from the Linux reference.\n'
        if [ "$status" = 0 ]; then status=2; fi
    else
        printf 'Fibers.csv matches the Linux reference.\n'
    fi
}
run_case 2D_demo tests/fixtures/2B_D9_ROI2.tif 105 86a15e61fde4edc15c7c476c84249fcd47ba88b74958f87fbe0a7e2955476ac0 Fiber_CenterlineLength
run_case 2D_ridge tests/fixtures/2B_D9_ROI2.tif 225 b6bd187c896f86f3c84a212fb32ccf175b4015f7bfee1e60eb69e420b780b5db Fiber_CenterlineLength
run_case 3D_continuity demo/fiber_phantom.ome.tif 3 3eaa1eab18ddfd9165bb1a026ad594932ff6c06c4868bfd8fdc9760ba355cf4e Fiber3D_PathLength_um
if [ "$status" = 2 ]; then
    printf 'Optional numeric comparison (Python 3): python3 "%s/tools/compare_exports.py" "%s"\n' "$root" "$out"
fi
exit "$status"
