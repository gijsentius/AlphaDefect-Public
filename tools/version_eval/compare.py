"""Compare a version_eval run with the upstream per-seed baselines, paired by seed.

Usage: python tools/version_eval/compare.py out/version_eval/game-v0.116.0 [--baseline out/version_eval/game-v0.115.0]

Without --baseline, compares with upstream's published per-seed results; with it, with an earlier version_eval run
(same seeds, so every character pairs).
"""
import csv, json, math, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# (baseline csv, game version of the baseline, paired?) — RV1 uses the post-v0.113 RNG, so only v0.113.x rows pair by seed.
BASELINES = {
    "defect": ("results/defect_v0.113.1_RV1/greedy-sims0.csv", "v0.113.1", True),
    "regent": ("results/table4/table4_regent_rv1_greedy-rules-off.csv", "v0.111.0", False),
    "silent": ("results/silent_v0.113.1_RV1/greedy-sims0.csv", "v0.113.1", True),
    "fool": ("results/table4/table4_fool_rv1_greedy.csv", "v0.113.1", True),
    "ironclad": ("results/table4/table4_ironclad_rv1_greedy.csv", "v0.113.1", True),
    "necrobinder": ("results/table3/table3_necrobinder_rv1_greedy-sims0.csv", "v0.113.1", True),
}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def mcnemar_p(b: int, c: int) -> float:
    """Exact two-sided McNemar (binomial) p-value."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def load_run(char_dir: Path) -> dict[str, bool]:
    return {r["seed"]: bool(r["win"]) for f in sorted(char_dir.glob("runs_s*.jsonl")) for r in map(json.loads, f.read_text().splitlines()) if r}


def main() -> None:
    args = sys.argv[1:]
    baseline_dir = Path(args.pop(args.index("--baseline") + 1)) if "--baseline" in args else None
    if baseline_dir:
        args.remove("--baseline")
    run_dir = Path(args[0])
    print(f"{'character':<12} {'new':>11} {'95% CI':>13} {'baseline':>18} {'diff':>6} {'only new/only old':>18} {'p':>7}")
    for char, (rel, base_ver, paired) in BASELINES.items():
        new = load_run(run_dir / char)
        if not new:
            continue
        if baseline_dir:
            old, base_ver, paired = load_run(baseline_dir / char), baseline_dir.name.removeprefix("game-"), True
        else:
            with open(ROOT / rel) as fh:
                old = {r["seed"]: r["win"] == "1" for r in csv.DictReader(fh)}
        n, k = len(new), sum(new.values())
        lo, hi = wilson(k, n)
        common = [s for s in new if s in old]
        k_old = sum(old[s] for s in common)
        diff = 100 * (k - sum(old[s] for s in new if s in old)) / max(len(common), 1)
        if paired:
            b = sum(new[s] and not old[s] for s in common)
            c = sum(old[s] and not new[s] for s in common)
            pair, p = f"{b}/{c}", f"{mcnemar_p(b, c):.3f}"
        else:
            pair, p = "unpaired", "-"
        print(f"{char:<12} {k:>4}/{n:<6} {100*lo:5.1f}–{100*hi:4.1f}% {k_old:>4}/{len(common):<4} {base_ver:<8} {diff:+5.1f} {pair:>18} {p:>7}")


if __name__ == "__main__":
    main()
