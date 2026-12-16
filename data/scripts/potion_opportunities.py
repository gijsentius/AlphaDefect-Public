"""Audit potion decisions in the two published Defect evaluations (game v0.111.0).

python3 -I data/scripts/potion_opportunities.py /path/to/alphadefect-evaluation-runs
See data/potion_opportunities.md for the sampling unit and optional NumPy probe.
"""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

# alphadefect-evaluation-runs/docs/replay-format.md. Keep the reader independent
# of the engine and the training environment.
REWARDS, SHOP = 5, 8
USE, DISCARD, TAKE, LEAVE, BUY = 3, 4, 10, 11, 14
POTION = 6
ROOMS = {1: "monster", 2: "elite", 3: "boss"}
VERSIONS = (103049, 130051)


def inventory(frame):
    return sorted(potion for potion, slot in frame["pot"])


def opportunities(header, frames):
    """One row per (act, floor, menu), starting at the first actionable offer."""
    fights = {(c["act"], c["floor"]): c["room"].lower() for c in header["combats"]}
    rows = {}
    pending = None
    steps = 0
    for t, frame in enumerate(frames):
        steps += 1
        if pending is not None:
            row, target, before = pending
            after = inventory(frame)
            if after.count(target) > before:
                row["taken"] = 1
                row["same_after_take"] = int(after == row["initial"])
            else:
                row["failed_attempts"] += 1
            pending = None
        menu, g = frame["d"], frame["g"]
        if menu not in (REWARDS, SHOP) or g[8]:
            continue
        act, floor, hp, max_hp, gold = g[:5]
        room = "shop" if menu == SHOP else ROOMS.get(g[9])
        if menu == REWARDS and (not room or fights.get((act, floor)) != room):
            continue  # event rewards can share a floor with an encounter
        choices = frame["c"]
        action = BUY if menu == SHOP else TAKE
        take = {i for i, (kind, obj, *_) in enumerate(choices) if kind == action and obj and obj[0] == POTION}
        kinds = {c[0] for c in choices}
        # RunSession.RewardsDecision and ShopDecision expose DISCARD when
        # the offer is blocked by full slots. The bottle is then absent from TAKE/BUY.
        if not take and DISCARD not in kinds:
            continue
        key = act, floor, menu
        if key not in rows:
            rows[key] = {
                "version": header["version"],
                "seed": header["seed"],
                "t": t,
                "act": act + 1,
                "floor": floor,
                "room": room,
                "hp": hp,
                "max_hp": max_hp,
                "gold": gold,
                "deck": len(frame["deck"]),
                "relics": len(frame["rel"]),
                "held": len(frame["pot"]),
                "full": int(DISCARD in kinds),
                "initial": inventory(frame),
                "take_attempts": 0,
                "failed_attempts": 0,
                "unverified_attempts": 0,
                "taken": 0,
                "same_after_take": None,
                "restricted": 0,
            }
        row = rows[key]
        selected = frame["a"]
        if selected in take:
            target = choices[selected][1][1]
            row["take_attempts"] += 1
            pending = row, target, inventory(frame).count(target)
        # Retrospective sensitivity check only. Never a feature or an inclusion rule.
        if menu == REWARDS and row["full"] and LEAVE in kinds:
            only_potions = all(i in take or c[0] in (USE, DISCARD, LEAVE) for i, c in enumerate(choices))
            if only_potions and (selected in take or choices[selected][0] in (DISCARD, LEAVE)):
                row["restricted"] = 1

    if steps != header["steps"]:
        raise ValueError(f"{header['seed']}: expected {header['steps']} decisions, read {steps}")
    if pending is not None:
        pending[0]["unverified_attempts"] += 1
    offered = {(a, f) for a, f, menu in rows if menu == REWARDS}
    taken = {(a, f) for a, f in offered if rows[a, f, REWARDS]["taken"]}
    for (act, floor, _), row in rows.items():
        del row["initial"]
        past = {(act, floor - k) for k in (1, 2, 3)}
        future = {(act, floor + k) for k in (1, 2, 3)}
        row.update(
            fights_prev3=len(past.intersection(fights)),
            offers_prev3=len(past & offered),
            offer_next3=int(bool(future & offered)),
            take_next3=int(bool(future & taken)),
            win=int(header["win"]),
        )
    return list(rows.values())


def read_version(root, version):
    base = root / "evaluations" / f"v{version}"
    meta = json.loads((base / "meta.json").read_text(encoding="utf-8"))
    if (meta["character"], meta["ascension"], meta["game_version"]) != ("Defect", 10, "v0.111.0"):
        raise ValueError(f"Unexpected evaluation metadata in {base}")
    with (base / "summary/runs.csv").open(encoding="utf-8", newline="") as f:
        runs = list(csv.DictReader(f))
    if sorted(r["seed"] for r in runs) != [f"RT{i:04d}" for i in range(1000)]:
        raise ValueError(f"Expected one run per RT seed in {base}")
    points = []
    for run in runs:
        seed = run["seed"]
        path = base / "replays" / f"{seed}.jsonl.gz"
        with gzip.open(path, "rb") as f:
            h = json.loads(next(f))
            if (h["seed"], h["version"], h["win"], h["steps"]) != (
                seed,
                version,
                run["result"] == "win",
                int(run["decisions"]),
            ):
                raise ValueError(f"Replay disagrees with its summary: {path}")
            points.extend(opportunities(h, map(json.loads, f)))
    return points, {r["seed"] for r in runs if r["routine_eval_seed"] == "yes"}


def describe(points):
    for label, group in (
        ("rewards", [r for r in points if r["room"] != "shop"]),
        ("shop", [r for r in points if r["room"] == "shop"]),
    ):
        for full in (0, 1):
            rows = [r for r in group if r["full"] == full]
            same = Counter(r["same_after_take"] for r in rows if r["taken"])
            print(
                f"{label} full={full}: {sum(same.values())}/{len(rows)} taken, "
                f"{same[1]} same as initial inventory; "
                f"{sum(r['failed_attempts'] for r in rows)} attempts without acquisition, "
                f"{sum(r['unverified_attempts'] for r in rows)} attempts missing next frame"
            )
    restricted = [r for r in points if r["full"] and r["restricted"]]
    print(f"Restricted full rewards: {sum(r['taken'] for r in restricted)}/{len(restricted)} taken")
    print("Full rewards by act (taken/opportunities): monster, elite, boss")
    for act in (1, 2, 3):
        counts = []
        for room in ROOMS.values():
            cell = [r for r in points if r["full"] and r["room"] == room and r["act"] == act]
            counts.append(f"{sum(r['taken'] for r in cell)}/{len(cell)}" if cell else "-")
        print(f"  Act {act}", *counts)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("records", type=Path)
    ap.add_argument("--points", type=Path, help="write a new CSV of decision locations and labels")
    ap.add_argument("--probe", action="store_true", help="compare held-out Brier scores (requires NumPy)")
    args = ap.parse_args()
    rows, routine = [], {}
    for version in VERSIONS:
        points, routine[version] = read_version(args.records, version)
        print(f"v{version}, {len(points)} opportunities")
        describe(points)
        rows.extend(points)
    if args.points:
        with args.points.open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    if args.probe:
        if routine[103049] != routine[130051] or len(routine[130051]) != 384:
            raise ValueError("Expected 384 shared routine evaluation seeds")
        probe(rows, routine[130051])


def split_seeds(seeds, routine):
    rest = sorted(set(seeds) - routine, key=lambda s: hashlib.sha256(("p3|" + s).encode()).digest())
    return set(rest[:300]), set(rest[300:416])  # test, validation, all other seeds train


def features(row):
    """Only information available at the first offer. The last two columns are the ablation."""
    hp = row["hp"] / row["max_hp"]
    x = [
        1.0,
        hp,
        (hp - 0.5) ** 2,
        row["max_hp"] / 100,
        row["gold"] / 200,
        row["deck"] / 30,
        row["relics"] / 10,
        row["offers_prev3"],
        row["fights_prev3"],
    ]
    x.extend(
        row["room"] == room and row["act"] == act for act in (1, 2, 3) for room in (*ROOMS.values(), "shop")
    )
    x.extend(row["floor"] == floor for floor in range(1, 51))
    return x + [row["held"], row["full"]]


def probe(rows, routine):
    """Fit on v130051 only. Resample seeds with all their decisions in each test set."""
    import numpy as np

    def sigmoid(z):
        return 1 / (1 + np.exp(-np.clip(z, -40, 40)))

    def fit(x, y, penalty):
        b = np.zeros(x.shape[1])
        reg = np.eye(len(b)) * penalty
        reg[0, 0] = 0  # unpenalized intercept
        for _ in range(60):
            p = sigmoid(x @ b)
            hessian = x.T @ ((p * (1 - p))[:, None] * x) + reg
            step = np.linalg.solve(hessian, x.T @ (p - y) + reg @ b)
            b -= step
            if np.max(np.abs(step)) < 1e-8:
                return b
        raise RuntimeError("Logistic fit did not converge")

    seeds = np.array([r["seed"] for r in rows])
    version = np.array([r["version"] for r in rows])
    test, val = split_seeds(seeds, routine)
    train = (version == 130051) & ~np.isin(seeds, list(test | val))
    valid = (version == 130051) & np.isin(seeds, list(val))
    data = np.array([features(r) for r in rows], dtype=float)
    for target in ("offer_next3", "take_next3", "win"):
        y = np.array([r[target] for r in rows])
        losses = []
        for x in (data[:, :-2], data):
            candidates = [fit(x[train], y[train], lam) for lam in (0.3, 3.0, 30.0, 300.0)]
            best = min(candidates, key=lambda b: np.mean((sigmoid(x[valid] @ b) - y[valid]) ** 2))
            losses.append((sigmoid(x @ best) - y) ** 2)
        for v in VERSIONS:
            mask = (version == v) & np.isin(seeds, list(test))
            baseline, slots = (loss[mask] for loss in losses)
            ids, group = np.unique(seeds[mask], return_inverse=True)
            counts = np.bincount(group)
            delta = np.bincount(group, weights=slots - baseline)
            rng = np.random.default_rng(20261215)
            draws = rng.integers(len(ids), size=(5000, len(ids)))
            boot = delta[draws].sum(1) / counts[draws].sum(1)
            lo, hi = np.quantile(boot, [0.025, 0.975])
            print(
                f"v{v} {target} ({len(ids)} seeds, {mask.sum()} points): "
                f"{baseline.mean():.7f} -> {slots.mean():.7f}, "
                f"delta {(slots - baseline).mean():+.7f} [{lo:+.7f}, {hi:+.7f}]"
            )


if __name__ == "__main__":
    main()
