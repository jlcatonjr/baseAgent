# Reproducing Experiment 1 v1.0

**Status:** Experiment 1 v1.0 is closed (Jim, in session, 6 November 2026; Kevin Vallier's email of the same day: Luna is
the last model). This page tells you where everything needed to reproduce it lives. It contains no results.

**Why this page exists.** baseAgent 2.0 starts on `main` after this point. From then on, `main` is free to change files
inside Experiment 1's code identity, so a checkout of `main` will not necessarily reproduce Experiment 1's identity
values. Reproduce Experiment 1 from the anchor tag and the 0.2 releases below, never from a later `main`.

## 1. The anchor

| | |
|---|---|
| Anchor tag | `exp1-v1.0`: an annotated tag, signed by Jim, on the commit that merges this page into `main` |
| What it holds | every configuration (v16 to v22), every approval file, the amendments and departures, the registered analysis records, all committed results, `results/final/` comparator blocks, and this page |

To check out the anchor: `git fetch origin tag exp1-v1.0 && git switch --detach exp1-v1.0`.

## 2. The framework each configuration ran on

Every configuration names its framework under `harness`: a signed tag, its commit, and a wheel built offline from that
commit. The wheels are published as assets of the GitHub releases of the same tag. Each was checked on 6 November 2026:
its tag resolves to the commit the configuration names, and the published wheel's SHA-256 equals the configuration's.

| Configuration | Tag | Commit | Wheel SHA-256 |
|---|---|---|---|
| v16 | `v0.2.3` | `3b4306df15293c85344c0e0b022741018a280a50` | `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337` |
| v17 | `v0.2.4` | `8ebf49aaa537e5647b744afbd959275fc2e20166` | `360fb93e702690f721a3ce9d675ccf181d944f0b11ad832cebe21368c44d6d62` |
| v18 | `v0.2.5` | `79e25f801cfdf450e905eceaeec38c5e070ab7e6` | `57fa09943cf3932c2ff9695614740a05f654a04df89dd807f52d0b61cab6fa04` |
| v19 | `v0.2.6` | `0023b79014e56d6f229486c7c2358852a0e16a5e` | `e66b13838e33f9d68e982036f5f60165dc352b4182cb64b3eaa3408633262c98` |
| v20 | `v0.2.7` | `c0ee55185b6a41c6d5fc7f9aaa8f1206b1bf27d8` | `0783e29c72c87b4c032146a26d2a9e6ff63cf5f4dd23f4bb34a14be0751effff` |
| v21 | `v0.2.8` | `e0d089cd1e8a23dfd729a8cac981313674a41e98` | `0facf23403b0c1ff337ae948d315b3d737d09b81bd403827067fab71f7009c46` |
| v22 | `v0.2.9` | `6fac2e35fdef92b7b06818020e6155790b7a9640` | `375ce763dbda7395d2da9a992f0af8826354d1a3c1a0f72a6f2d0703d4559cd0` |

Install a framework as the configurations require: `docs/operator/install-0.2.md` (at the anchor), with
`pip install --require-hashes` against the wheel's SHA-256 above. The paid path refuses any other wheel
(`identity.require_paid_v02`).

## 3. Which run and analysis belongs to which model

`results/t51/README.md`, section "The analyses", names for each model the configuration, the run checkout commit, the
analysis code identity and the SHA-256 of its `ANALYSIS.json`. Every run checkout commit it names was checked on
6 November 2026 to be reachable from a branch or tag on GitHub.

The analysis code lives in these places:
- **The registered analysis** (`881628d9…`): `main` up to `44389764ca2112ea9f10c2382cc439d1488df331`, the commit before
  #229.
- **Luna's runs:** the branch `exp1/t51-luna-v22-registered-analysis` at `e4a00ecf2297e792992dfee01020c017fd47ffbb`
  (never merged). The earlier `exp1/t51-luna-registered-analysis` holds the v21 attempt.
- **jev-1.13:** the recorded departure and the v7 freeze, as `results/t51/README.md` describes.

## 4. What must never be deleted

These refs hold Experiment 1 v1.0, and none of them may be deleted, moved or force-pushed:
- the tags `exp1-v1.0`, `v0.1.0`, and `v0.2.0` to `v0.2.9`, and their GitHub releases with their wheels;
- the branches `release/0.2*`, `exp1/t51-results`, `exp1/t51-luna-registered-analysis`,
  `exp1/t51-luna-v22-registered-analysis` and `exp1/final-comparators-v16-v19-v20-2026-10-30`.

Deleting any of them is destructive: it needs a logged `@security` clearance before it happens (C-5) and Jim's word.

## 5. Making the repository public, or rewriting its history

Neither is decided. If either happens, keep these refs and assets intact, or copy them to an archive first and record
where they went on this page.
