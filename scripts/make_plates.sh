#!/bin/bash
# Generate and slice-verify Bambu Studio .3mf print plates for quick_change.
#
# Usage:
#   ./scripts/make_plates.sh                 # Bambu Lab A1 (one filament per plate)
#   ./scripts/make_plates.sh --mixed         # pack multiple filaments per plate
#   ./scripts/make_plates.sh --printer P1S   # target another Bambu printer
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
PLATES="$HERE/plates.py"

(cd "$HERE" && python3 generate.py > /dev/null)

WRAP=""
cleanup() { [ -n "$WRAP" ] && rm -f "$WRAP"; }
trap cleanup EXIT

if [ -z "${BAMBU_STUDIO:-}" ]; then
  if command -v bambu-studio >/dev/null 2>&1; then
    export BAMBU_STUDIO="$(command -v bambu-studio)"
  elif command -v flatpak >/dev/null 2>&1 && flatpak info com.bambulab.BambuStudio >/dev/null 2>&1; then
    FP_BASE="/var/lib/flatpak/app/com.bambulab.BambuStudio/current/active/files"
    if [ ! -d "$FP_BASE" ]; then
      FP_BASE="$HOME/.local/share/flatpak/app/com.bambulab.BambuStudio/current/active/files"
    fi
    export BAMBU_PROFILES="${BAMBU_PROFILES:-$FP_BASE/share/BambuStudio/profiles/BBL}"
    WRAP="$(mktemp /tmp/bambu-flatpak-XXXXXX.sh)"
    cat > "$WRAP" <<'EOF'
#!/bin/bash
exec flatpak run --filesystem=host --filesystem=/tmp com.bambulab.BambuStudio "$@"
EOF
    chmod +x "$WRAP"
    export BAMBU_STUDIO="$WRAP"
  fi
fi

cd "$REPO"
exec python3 "$PLATES" "$@"
