"""Run directly with python3 -I data/scripts/test_potion_opportunities.py."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import potion_opportunities as audit

DISCARD = [4, [6, 101, 1, 0]]
LEAVE = [11, None]
CARD = [10, [9, 42, 8, 0]]
TAKE = [10, [6, 102, 8, 0]]
BUY = [14, [6, 102, 8, 0]]


def frame(*choices, potions=(101, 101), floor=4, act=0, room=1, menu=5, a=0):
    return {
        "d": menu,
        "g": [act, floor, 50, 75, 100, 0, 0, 0, 0, room],
        "deck": [],
        "rel": [],
        "pot": [[p, i] for i, p in enumerate(potions)],
        "c": choices,
        "a": a,
    }


def run(*frames, steps=None):
    combats = {(f["g"][0], f["g"][1]) for f in frames if f["d"] == 5}
    header = {
        "version": 130051,
        "seed": "RT0000",
        "win": False,
        "steps": len(frames) if steps is None else steps,
        "combats": [{"act": a, "floor": f, "room": "Monster"} for a, f in combats],
    }
    return audit.opportunities(header, frames)


class PotionOpportunities(unittest.TestCase):
    def test_early_swap_before_card(self):
        (row,) = run(
            frame(CARD, DISCARD, LEAVE, a=1),
            frame(TAKE, CARD, LEAVE, potions=(101,)),
            frame(CARD, LEAVE, potions=(101, 102)),
        )
        self.assertEqual((row["t"], row["held"], row["full"]), (0, 2, 1))
        self.assertEqual((row["taken"], row["restricted"], row["same_after_take"]), (1, 0, 0))

    def test_discard_then_pick_card_then_take_potion(self):
        (row,) = run(
            frame(DISCARD, CARD, LEAVE),
            frame(CARD, TAKE, LEAVE, potions=(101,)),
            frame(TAKE, LEAVE, potions=(101,)),
            frame(LEAVE, menu=11, potions=(101, 102)),
        )
        self.assertEqual((row["full"], row["taken"], row["restricted"]), (1, 1, 1))

    def test_decline_after_card_counts_once(self):
        (row,) = run(frame(CARD, DISCARD, LEAVE), frame(LEAVE, DISCARD))
        self.assertEqual((row["full"], row["taken"], row["restricted"]), (1, 0, 1))

    def test_same_type_and_duplicate_bottles(self):
        (row,) = run(
            frame(DISCARD, LEAVE), frame([10, [6, 101, 8, 0]], LEAVE, potions=(101,)), frame(LEAVE, menu=11)
        )
        self.assertEqual(row["same_after_take"], 1)
        self.assertIsNone(run(frame(TAKE, LEAVE, potions=()))[0]["same_after_take"])

    def test_card_only_and_event_rewards_are_excluded(self):
        self.assertEqual(run(frame(CARD, LEAVE), frame(TAKE, LEAVE, room=6)), [])

    def test_shop_is_separate_and_never_counts_towards_reward_refill(self):
        old, shop = run(frame(LEAVE, DISCARD), frame(BUY, LEAVE, floor=5, menu=8, room=5, potions=()),
                        frame(LEAVE, floor=5, menu=8, room=5, potions=(102,)))
        self.assertEqual((shop["room"], shop["full"], shop["taken"]), ("shop", 0, 1))
        self.assertEqual((old["offer_next3"], old["take_next3"]), (0, 0))

    def test_window_excludes_current_floor_and_stops_at_act_boundary(self):
        first, second, third = run(
            frame(TAKE, LEAVE, potions=()),
            frame(LEAVE, DISCARD, floor=7),
            frame(TAKE, LEAVE, potions=(), floor=8, act=1),
        )
        self.assertEqual((first["offer_next3"], first["take_next3"]), (1, 0))
        self.assertEqual((second["offer_next3"], second["take_next3"]), (0, 0))
        self.assertEqual(third["offers_prev3"], 0)

    def test_features_exclude_labels_and_checkpoints(self):
        (row,) = run(frame(LEAVE, DISCARD))
        changed = dict(
            row,
            version=103049,
            seed="RT0001",
            t=41,
            win=1,
            taken=1,
            restricted=0,
            same_after_take=0,
            offer_next3=1,
            take_next3=1,
        )
        self.assertEqual(audit.features(row), audit.features(changed))

    def test_repeated_seeds_stay_together(self):
        seeds = [f"RT{i:04d}" for i in range(1000)]
        routine = set(seeds[:384])
        test, val = audit.split_seeds(seeds * 2, routine)
        self.assertEqual((len(test), len(val)), (300, 116))
        self.assertFalse(test & val or routine & (test | val))
        self.assertEqual((test, val), audit.split_seeds(reversed(seeds), routine))

    def test_failed_buy_is_not_acquisition(self):
        row, = run(frame(BUY, LEAVE, menu=8, room=5, potions=(101,)),
                   frame(BUY, LEAVE, menu=8, room=5, potions=(101,), a=1))
        self.assertEqual((row["take_attempts"], row["failed_attempts"], row["taken"]), (1, 1, 0))

    def test_failed_reward_is_not_a_later_pickup(self):
        earlier, blocked = run(frame(LEAVE, DISCARD, floor=3),
                               frame(TAKE, LEAVE, potions=(101,), floor=4),
                               frame(LEAVE, potions=(101,), floor=4))
        self.assertEqual((earlier["offer_next3"], earlier["take_next3"]), (1, 0))
        self.assertEqual((blocked["failed_attempts"], blocked["taken"]), (1, 0))

    def test_terminal_attempt_is_unverified(self):
        row, = run(frame(TAKE, LEAVE, potions=()))
        self.assertEqual((row["take_attempts"], row["unverified_attempts"], row["taken"]), (1, 1, 0))

    def test_incomplete_replay(self):
        with self.assertRaisesRegex(ValueError, "expected 2 decisions"):
            run(frame(LEAVE), steps=2)


if __name__ == "__main__":
    unittest.main()
