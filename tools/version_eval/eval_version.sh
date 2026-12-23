#!/usr/bin/env bash
# Greedy fixed-seed evaluation of every released network on one game version.
# Usage: tools/version_eval/eval_version.sh <game-dir, e.g. game-v0.115.0> [runs=1000] [envs=14] [characters...]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
GAME_DIR="$1"; RUNS="${2:-1000}"; ENVS="${3:-14}"; shift $(( $# < 3 ? $# : 3 ))
CHARS=("${@:-DEFECT REGENT SILENT FOOL IRONCLAD NECROBINDER}"); CHARS=(${CHARS[@]})
export PATH="$HOME/.dotnet:$PATH" DOTNET_ROOT="$HOME/.dotnet"

declare -A CKPT=(
  [DEFECT]=weights/files_v1/student_e_v165018.pt   [REGENT]=weights/files_v2/regent_student_e8.pt
  [SILENT]=weights/files_v4/silent_ema_v26428.pt    [FOOL]=weights/files_v5/fool_ema_v24181.pt
  [IRONCLAD]=weights/files_v6/ironclad_ema_v24782.pt [NECROBINDER]=weights/files_v6/necrobinder_raw_v25875.pt)
declare -A FMT=([DEFECT]=19 [REGENT]=20 [SILENT]=23 [FOOL]=27 [IRONCLAD]=28 [NECROBINDER]=28)

OUT="$ROOT/out/version_eval/$(basename "$GAME_DIR")"
mkdir -p "$OUT"
cd "$ROOT/$GAME_DIR"
for c in "${CHARS[@]}"; do
  echo "== $c ($(date +%H:%M:%S))"
  "$ROOT/.venv/bin/python" -I tools/ability_test.py --character "$c" --ckpt "$ROOT/${CKPT[$c]}" \
    --obs-format "${FMT[$c]}" --asc 10-10 --runs "$RUNS" --seeds-file "$ROOT/seeds/RV1.json" \
    --envs "$ENVS" --device cpu --out "$OUT/${c,,}" 2>&1 | grep -v '^\s*$' | tail -3
done
