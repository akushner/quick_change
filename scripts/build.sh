#!/bin/bash
# Rebuild all Quick-Change parts, assemblies, verification, STL report, and overhang audit.
#
#   ./scripts/build.sh                        # rebuild everything + verify + report + overhangs
#   ./scripts/build.sh harness_plate          # rebuild one part + assemblies + checks
#   ./scripts/build.sh --profile validation_mock --clincher-style legacy_rectangular
#   FITS=fits-loose.json ./scripts/build.sh   # apply custom clearance overrides
set -euo pipefail

if [ -n "${FITS:-}" ]; then
  [ -f "$FITS" ] || { echo "no fits file $FITS" >&2; exit 1; }
  export FITS="$(cd "$(dirname "$FITS")" && pwd)/$(basename "$FITS")"
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
cd "$HERE"
if [ -z "${FITS:-}" ] && [ -f "$REPO/fits.json" ]; then
  export FITS="$REPO/fits.json"
fi
export CLI="${SOLIDCRAFT_CLI:-solidcraft-cli}"

# Separate generator flags (--foo) from optional part names
GEN_ARGS=()
PART_ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --profile|--profile-file|--config-file|--clincher-style|\
    --o-ring-boss-width|--o-ring-boss-length|--o-ring-boss-top-z-offset|\
    --o-ring-groove-depth|--stem-pitch-deg|--pitch-deg)
      GEN_ARGS+=("$1" "$2")
      shift 2
      ;;
    --with-legacy-stem|--describe)
      GEN_ARGS+=("$1")
      shift
      ;;
    *)
      PART_ARGS+=("$1")
      shift
      ;;
  esac
done

python3 generate.py "${GEN_ARGS[@]}"
mkdir -p build/logs "$REPO/solidcraft" "$REPO/step" "$REPO/stl"

if [ "${#PART_ARGS[@]}" -eq 1 ] && [ "${PART_ARGS[0]}" = "assembly" ]; then
  parts=()
elif [ "${#PART_ARGS[@]}" -gt 0 ]; then
  parts=("${PART_ARGS[@]}")
else
  mapfile -t parts < <(cut -f1 build/parts.txt)
fi

one() {
  cd build || exit 1
  if "$CLI" run "$1.json" --save "../../solidcraft/$1.solidcraft" --out "../../step/$1.step" --quiet \
      > "logs/$1.txt" 2>&1; then
    echo "ok    $1"
  else
    echo "FAIL  $1"
    tail -c 900 "logs/$1.txt"
    echo
    exit 1
  fi
}
export -f one

if [ "${#parts[@]}" -gt 0 ]; then
  printf '%s\n' "${parts[@]}" | xargs -P 6 -I{} bash -c 'one "$1"' _ {}
fi

for asm in assembly assembly_vac_u_lock; do
  echo "building $asm"
  (cd build && "$CLI" run "$asm.json" --save "../../solidcraft/$asm.solidcraft" --out "../../step/$asm.step" \
      --quiet > "logs/$asm.txt" 2>&1) || {
    echo "FAIL  $asm"
    tail -c 900 "build/logs/$asm.txt"
    exit 1
  }
done

FAIL=0
echo "--- verify.py ---"
if ! python3 verify.py | tee build/verify.txt; then
  FAIL=1
fi

echo "--- report.py ---"
if ! python3 report.py "$REPO" | tee build/report.txt; then
  FAIL=1
fi

echo "--- overhangs.py ---"
if python3 overhangs.py "$REPO" > build/overhangs.txt 2>&1; then
  cat build/overhangs.txt
else
  cat build/overhangs.txt
  echo "NOTE: overhangs.py flagged unreviewed overhang faces (see scripts/build/overhangs.txt)." >&2
  FAIL=1
fi

exit "$FAIL"
