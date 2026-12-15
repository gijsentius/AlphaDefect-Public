# Code for game v0.115.0

This standalone supplement adapts the v0.114.0 snapshot to [Slay the Spire 2 v0.115.0 public beta](https://store.steampowered.com/news/app/2868840/view/737064457493021249) (Steam build 27301894). It includes the earlier checkpoint-format and search fixes; the older engine directories used for published experiments remain separate. No released checkpoint was trained on v0.115.0, and this supplement does not change or reproduce any paper result.

[中文版与验证记录](../zh/游戏更新v0.115.0/适配报告.md)

## Build and evaluate

Use .NET 9 and Python 3.12 with NumPy and PyTorch. Prepare the DLLs and localization from **your own matching game installation** using the [root quick start](../README.md#quick-start-play-a-released-network), setting $V to v0.115.0. No game files or new weights are distributed here. This snapshot supports the C# headless engine; it does not include a live mod or a port of the independent simulator.

    cd game-v0.115.0
    dotnet build engine/Sts2Headless -c Release -p:Sts2GameVersion=v0.115.0
    dotnet engine/Sts2Headless/bin/Release/net9.0/Sts2Headless.dll selfcheck 3
    STS2_TEST_REAL_ENGINE=1 PYTHONPATH=python python -m unittest discover -s tests -v

For example, after downloading and verifying the official project's weights-v6 asset in the location shown below:

    python -I tools/ability_test.py --character IRONCLAD \
      --ckpt ../weights/files_v6/ironclad_ema_v24782.pt \
      --asc 10-10 --runs 2 --envs 1 --seed-prefix UPDATE115 --out /tmp/ironclad-v115

The evaluator uses the checkpoint's recorded observation format (28 for Ironclad v24,782; 27 for Fool v24,181). The default for model-free callers and training is unchanged. For an older checkpoint without format metadata, omit the override to use the engine default or pass --obs-format explicitly. Known formats must agree with any override and across ensemble members. The opt-in canonical_draw switch remains off by default.

## Port and limits

- Updated the HP-loss preview and Fool melody APIs, and skipped the native-only log-path recording in headless mode. The observation counts held melodies after Steady Cadence clears them, handles Harmonic Shield's separate block gains, and updates previews for upgraded Optimism and other changed Fool effects.
- Refreshed the normalized content catalog. One vocabulary key was appended (2,559 → 2,560), with old IDs unchanged. Both tested old networks align their content features by name (1,185 of 1,195 old columns match the new 1,201-column catalog); new feature columns and the new embedding rows were zero-initialized.
- Damage and gain features remain predictions, not a second implementation of every game mechanic. The 200-fight Fool gain probes agreed on 56/56 energy checks and 462/470 hand-gain checks in both formats. The 300-fight damage/kill/block probe has mismatches; four completed checkpoint runs establish compatibility, not comparable performance or a win-rate estimate.

## Verification

| Check | Result |
|---|---|
| C# build | 0 errors; 4 existing nullable-reference warnings |
| Real v0.115.0 self-check | 120 smoke scenarios across all six characters; no exceptions, stalls or unknown keys |
| State clone round-trip | 60 combat and 24 run cases, 2,692 compared frames, zero differences |
| Checkpoint and Fool mechanic tests | 11 passed, including format-27/29 fixtures for Optimism, Harmonic Shield and Steady Cadence |
| Search regressions | 31 discovered tests passed; the opt-in v24,181 search test and cross-directory live reseeding check also passed when run separately |
| Checkpoint smoke | Two A10 runs each with the published, checksum-verified Ironclad v24,782 EMA and Fool v24,181 EMA on CPU; all reached a terminal result |

See the [Chinese validation record](../zh/游戏更新v0.115.0/适配报告.md) for reproduction commands and limits.
