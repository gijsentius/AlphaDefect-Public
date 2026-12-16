# Which potion choices would a branch study sample?

[Open problem P3](../docs/12_open_problems_and_collaboration.md#p3-out-of-combat-credit-assignment)
suggests comparing continuations from the same out-of-combat state. For potions,
the starting point matters. With full slots a player can discard an old bottle
before picking a card. Sampling only screens where the other rewards are gone
can lose precisely those early exchanges.

## Reproduce from public records

Run from the repository root with Python 3. The counts use only the standard
library. The optional probability comparison needs NumPy. Both run on CPU
without the game or any policy weights.

```sh
git clone --filter=blob:none --sparse https://github.com/hmty-CHEN/alphadefect-evaluation-runs.git out/records
git -C out/records checkout d6d366518b84a98b39602847cceadc0933c6c6f6
git -C out/records sparse-checkout set evaluations/v103049/replays evaluations/v103049/summary evaluations/v130051/replays evaluations/v130051/summary
python3 -I data/scripts/test_potion_opportunities.py
python3 -I data/scripts/potion_opportunities.py out/records --probe --points out/potion_points.csv
```

Omit `--probe` to skip fitting. Omit `--points` to print only the summary.
The CSV requires a new path. Its `version`, `seed` and zero-based decision
index `t` locate the first opportunity in the [replay](https://github.com/hmty-CHEN/alphadefect-evaluation-runs/blob/d6d366518b84a98b39602847cceadc0933c6c6f6/docs/replay-format.md).
CSV act numbers start at one.

## What counts as an opportunity?

Count once per run, act, floor and menu type. Start at the first offered potion
take or purchase, or at the first discard option that would free a slot.
In [RunSession](../game-v0.111.0/engine/Sts2Headless/Engine/RunSession.cs)
the reward and shop menus expose discard when full slots block a reward or
an affordable purchase. Inferring full slots this way avoids assuming a fixed
capacity. Offers with neither a displayed take/buy nor a discard are outside the
sample. Post-combat rewards must match the fight and room type, which excludes
event reward menus even if the event included a fight.

Follow the menu through card selection, discards and other steps. A floor
counts as a pickup if the selected potion's count increases from the action
frame to the next frame, whether it was taken as a reward or bought. This
also catches discarding and reacquiring the same potion type. In the CSV,
`take_attempts` counts selected actions, `failed_attempts` counts actions
without acquisition, and `unverified_attempts` counts actions without a next
frame. `taken` marks floors with a confirmed pickup.

The two greedy Defect A10 checkpoints played the same 1,000 RT seeds on
v0.111.0. Each cell shows floors with a confirmed pickup / opportunity floors.

| Checkpoint | Rewards, space | Rewards, full | Shop, space | Shop, full |
|---|---:|---:|---:|---:|
| v103049 | 5,712/5,724 | 1,200/3,822 | 744/1,633 | 226/1,992 |
| v130051 | 6,131/6,140 | 1,277/3,874 | 641/1,624 | 282/2,019 |

Three checks help interpret these counts.

* **Selection.** On v130051, full-slot take frequency was 32.96%. Restricting
  the sample to floors where the policy eventually faced only potion actions
  and leave, then chose take, discard or leave, gives 418/2,880
  (14.51%). This retrospective filter depends on play after the first offer.
  The CSV marks it as `restricted` only for this comparison.
* **Inventory.** In 23 of the 1,277 takes, the types and counts immediately
  after the last take matched the inventory at the first opportunity.
  For example, the policy discarded Fairy in a Bottle and took another one
  at [RT0691, decisions 356–357](https://github.com/hmty-CHEN/alphadefect-evaluation-runs/blob/d6d366518b84a98b39602847cceadc0933c6c6f6/evaluations/v130051/transcripts/RT0691.txt#L1076-L1079).
  `same_after_take` compares the inventory after the last confirmed pickup
  with the inventory at the first opportunity; it is blank without a
  confirmed pickup.
* **Blocked attempts.** In v103049's [RT0447 replay](https://github.com/hmty-CHEN/alphadefect-evaluation-runs/blob/d6d366518b84a98b39602847cceadc0933c6c6f6/evaluations/v103049/transcripts/RT0447.txt#L1533-L1541),
  seven reward takes and sixteen shop purchases after acquiring Sozu did not
  add a potion. The shop attempts did not deduct gold. They affected seven
  reward floors and two shop floors. All selected potion actions succeeded in the
  v130051 sample.

The report also breaks down full-slot rewards by act and fight type. A dash
means no observed opportunities, including both Act 3 boss fights here.

## Does slot information help predict later pickups?

The optional probe fits separate ridge logistic regressions for a subsequent
post-combat offer, a confirmed subsequent post-combat pickup, and winning the run.
Both short targets use floors +1 through +3 in the same act, excluding shops
and events. Death and act transitions shorten the opportunity window.
These are probabilities under the recorded policy, including survival.

The baseline uses act and room, floor, HP fraction and its centered square,
max HP, gold, deck and relic counts, and counts of fights and post-combat
offers in the preceding three floors of the act. The second model adds the
number held and the full-slot flag at the first opportunity. Neither model
uses the selected action, the retrospective filter or later inventory.

Group by seed across checkpoints. Fit on 584 v130051 seeds including all 384
routine seeds, choose the penalty by validation Brier score on 116 seeds,
then evaluate on the other 300 seeds. Each decision has equal weight.
The table covers the 4,131 v130051 test decisions. Lower Brier scores are
better. Intervals resample whole test seeds 5,000 times with paired predictions.

| Target | Baseline | With slots | Change in Brier score (95% interval) |
|---|---:|---:|---:|
| Later offer | 0.211401 | 0.211308 | −0.000093 [−0.000426, +0.000238] |
| Later take | 0.192322 | 0.188109 | −0.004213 [−0.006222, −0.002155] |
| Run win | 0.156030 | 0.154677 | −0.001353 [−0.003058, +0.000298] |

The later-take result has the same direction on v103049 (3,959 decisions,
change −0.004713). The checkpoints share test seeds. These exploratory
intervals cover seed sampling only and have no multiple-comparison correction.

For a paired study, branch at the first actionable offer and keep non-potion
rewards available in both arms. The current records show only one continuation
per state. They cannot establish whether swapping a particular bottle would
improve the run or explain the value head's error.
