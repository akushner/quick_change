#!/bin/bash
# Render PNG snapshots and a sliding-dovetail GIF into snapshots/. Run after build.sh.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
CLI="${SOLIDCRAFT_CLI:-solidcraft-cli}"
OUT="$REPO/snapshots"
mkdir -p "$OUT" "$HERE/build/logs"

EMPTY="$HERE/build/empty_shot.json"
echo '{"commands":[]}' > "$EMPTY"

shot() {   # design name width height camera
  local design="$1" name="$2" w="$3" h="$4" cam="$5"
  if "$CLI" snapshot "$EMPTY" --in "$REPO/solidcraft/$design.solidcraft" \
      --out "$OUT/$name.png" --camera "$cam" --width "$w" --height "$h" \
      --no-grid --no-axes > /dev/null 2>&1; then
    echo "ok    $name.png"
  else
    echo "FAIL  $name.png"
    return 1
  fi
}

shot assembly            clincher_assembly   1400 1100 '{"target":[0,65,25],"yaw":2.45,"pitch":0.42,"distance":215}'
shot assembly_vac_u_lock vac_u_lock_assembly 1400 1100 '{"target":[0,68,42],"yaw":2.45,"pitch":0.32,"distance":225}'
shot harness_plate       harness_plate       1400 1000 '{"target":[0,66,6],"yaw":2.52,"pitch":0.52,"distance":195}'
shot fit_test_track      fit_test_track      1200 900  '{"target":[0,96,6],"yaw":2.52,"pitch":0.52,"distance":135}'

# Centerline cutaway of the clincher assembly (shows toy cavity, 0.10 mm dovetail clearance, Concept 2 cantilever latch)
if "$CLI" snapshot "$EMPTY" --in "$REPO/solidcraft/assembly.solidcraft" \
    --out "$OUT/clincher_section.png" --section x=0 \
    --camera '{"target":[0,66,24],"yaw":-1.42,"pitch":0.20,"distance":205}' \
    --width 1400 --height 1000 --no-grid --no-axes > /dev/null 2>&1; then
  echo "ok    clincher_section.png"
else
  echo "FAIL  clincher_section.png"
fi

# Sliding clincher animation GIF
cat > "$HERE/build/anim_clincher.json" <<EOF
{"commands":[
  {"command":"motion.export_animation","params":{
    "study":"Slide",
    "path":"$OUT/slide_clincher.gif",
    "samples":41,
    "width":640,
    "height":500,
    "fps":20,
    "grid":false,
    "axes":false,
    "camera":{"target":[0,78,25],"yaw":2.45,"pitch":0.42,"distance":235}
  }}
]}
EOF
if "$CLI" run "$HERE/build/anim_clincher.json" --in "$REPO/solidcraft/assembly.solidcraft" \
    --quiet > "$HERE/build/logs/anim_clincher.txt" 2>&1; then
  echo "ok    slide_clincher.gif"
else
  echo "FAIL  slide_clincher.gif"
  tail -c 600 "$HERE/build/logs/anim_clincher.txt"
fi
