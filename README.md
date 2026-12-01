# Team 42 — a sumo commander designed from measurements

**Physical AI Builders Day, Paris, 1 December 2026 · Track 1, DuckFightClub (MicroDuck sumo) · simulation only**

`policies/team42-fighter.onnx` is one self-contained ONNX file (`sumo_v1`, `[1,72] → [1,14]`, 803 KB).
Inside it: a small tactical commander written as plain ONNX operators, which feeds velocity commands to the
frozen Alpha Walking network shipped with the kit. No Python runs during a bout.

Everything in this repository was built during the event, starting from the DuckFightClub starter kit v0.2.0.
Built with Claude Code (AI assistance for writing the code and running the experiments).

## Result

Held-out seeds 101–105, 30 s bouts, nine opponents, both starting sides. Same pool and seeds for both fighters.

| 0.5 m ring, 90 bouts per fighter | Team 42 | Kit starter |
|---|---|---|
| Wins | 29 (32%) | 9 (10%) |
| Losses | 21 (23%) | 15 (17%) |
| Draws | 40 | 66 |
| Wins minus losses | +8 | -6 |
| Bouts where it fell | 25 | 18 |
| Head-to-head, Team 42 against the starter (W-L-D) | 2-3-5 | |

| 1 m ring, 90 bouts per fighter | Team 42 | Kit starter |
|---|---|---|
| Wins | 13 (14%) | 2 (2%) |
| Losses | 13 (14%) | 1 (1%) |
| Draws | 64 | 87 |
| Wins minus losses | 0 | +1 |
| Bouts where it fell | 36 | 15 |
| Head-to-head, Team 42 against the starter (W-L-D) | 1-1-8 | |

On the 0.5 m ring we win about three times as many bouts as the kit starter against the same pool (29 against 9),
mostly by turning draws into wins against the organiser's built-in tactics. The price: we also lose more bouts
(21 against 15) and fall more often (25 against 18). On the 1 m ring our fighter is more decisive but not better:
13 wins and 13 losses, where the starter draws 87 bouts out of 90, and we fall in 36 bouts against 15.
**Head-to-head against the starter the result is level** on both rings (2-3-5 and 1-1-8; 4-3-1 on the design seeds).

## How we worked

1. **Measure the walker** before writing any tactics.
2. **Read bouts step by step** to see how they are really won and lost.
3. **Add one rule per failure** we actually observed.
4. **Keep what survives, write down what did not.**
5. **Report on seeds that were never used for design.**

## 1. What the frozen walker really does

We sent constant commands to the Alpha walker, alone in a 3 m ring, for 6 s and measured its real motion over the
last 5 s (`probe_walker.py`, `probe_pose.py`; raw data in `results/walker_probe*.json`; one seed per command).

| Command: forward m/s, sideways m/s, yaw rad/s | Measured forward m/s | Measured sideways m/s | Measured yaw rad/s |
|---|---|---|---|
| 0.2, 0, 0 | 0.00 | 0.00 | 0.00 |
| 0.3, 0, 0 | 0.14 | 0.01 | 0.00 |
| 0.45, 0, 0 | 0.21 | 0.00 | −0.01 |
| 0.6, 0, 0 | 0.27 | −0.06 | −0.09 |
| 0.8, 0, 0 | 0.32 | −0.14 | −0.20 |
| 1.0, 0, 0 | 0.29 | −0.25 | −0.29 |
| −0.3, 0, 0 | 0.00 | 0.00 | 0.00 |
| 0, 0.3, 0 | 0.00 | 0.06 | −0.01 |
| 0, 0, 0.8 | 0.00 | 0.00 | 0.00 |
| 0, 0, 1.0 | 0.00 | 0.00 | 0.01 |
| 0, 0, 1.2 | 0.00 | 0.01 | 0.73 |
| 0, 0, 2.0 | 0.01 | 0.00 | 1.32 |
| 0, 0, 3.0 | 0.00 | −0.01 | 2.07 |

What this told us:

- **Dead zones.** A forward command of 0.2 m/s or less, or a yaw command of 1.0 rad/s or less, does nothing: the
  walker stands still. At 1.2 rad/s it turns at 0.73 rad/s.
- **No reverse gait.** A command of −0.3 m/s produces no motion, so "back away from the edge" is not available;
  the robot has to turn round.
- **Real speed is about 45 % of the command.** Above 0.6 the walker gains little speed and drifts sideways.
- **Sideways walking exists but is slow** (0.06 m/s for a 0.3 command).
- **Pose commands are dangerous.** Body-pose commands 0–2 at ±0.3 made the walker fall in all 6 runs; the other
  body and head commands changed little. We keep every pose command at zero.

One consequence for the starter commander: when its target is behind it, it asks for zero forward speed and a
yaw of ±0.8 rad/s (its `turn_limit`). In our probe that exact command produces no rotation at all.

## 2. How bouts are really decided

We logged, for every bout, whether each duck ended up on the ground (trunk tilted more than 60°). Over 80 design
bouts of our mid-development variants (`g_brake60`, `m_stand`, `n1_selfdown`, seeds 1–4, 0.5 m ring):

| Outcome | Both upright | Only the opponent fell | We fell |
|---|---|---|---|
| Win | 16 | 15 | 6 |
| Draw | 1 | 10 | 13 |
| Loss | 6 | 1 | 12 |

- A duck that falls rarely recovers (we saw one brief recovery in the traces), and it can slide itself out of the
  ring while thrashing: an early variant lost 4 of 8 bouts by ring-out against an opponent that never moves.
- 31 of our 37 wins came while we stayed upright; 12 of our 19 losses came after we fell.
- 10 draws were bouts where the opponent was down and we did not finish: the open problem of this entry (see Limits).

Bout records and step-by-step traces (`trace.py`, `trace_cmd.py`) showed three concrete ways of losing: leaving the
ring almost on our own (one bout lost in 2.5 s after 0.36 s of contact), tripping over an opponent we had just
knocked down, and being shoved sideways while spinning on the spot.

## 3. The commander

All rules work in the robot's own yaw frame, from observations 61–71 (opponent, ring) and 5 (own tilt).
Source: `fighter.py`, function `commander`. Parameters: `params/team42.json`.

| # | Rule | Why (what we measured or saw) |
|---|---|---|
| 1 | Target in the front cone: walk at command 0.6 and steer. | 0.6 is the fastest command with little sideways drift (0.27 m/s real). |
| 2 | Target outside the cone or behind: spin on the spot at 2.5 rad/s, no forward command. | Weak yaw commands fall in the dead zone; 2.0–3.0 gives 1.3–2.1 rad/s. |
| 3 | Brake: no forward command when the free distance straight ahead to the ring edge is under 0.18 m. | We were walking out by ourselves. Free distance = `cx + sqrt(R² − cy²)`, with `(cx, cy)` the ring centre in our frame. |
| 4 | Push-through: the brake relaxes to 0.05 m only if the opponent is in front, within 0.22 m, and nearer the edge than we are. | Otherwise the brake would stop us just before a ring-out. |
| 5 | Edge defence: under 0.10 m of margin, turn back to the centre, but only if the opponent is not the one nearer the edge. | Starter rule, restricted so that it does not cancel a winning push. |
| 6 | Opponent on the ground (uprightness under 0.5): stop and keep clear. | Walking into a fallen duck made us trip in the traces; standing halved our falls. |
| 7 | We are on the ground (gravity z above −0.5): send a zero command. | A fallen walker that keeps receiving walk commands thrashes and can slide out. |

`selftest.py` checks these rules on hand-made observations and on 2,000 random ones (finite output).

## 4. Results on held-out seeds

Seeds 101–105 were never used while designing. Every seed is played from both starting sides. Opponents:
the kit's `rookie-starter`, two more fighters built with the kit's own `make_fighter.py` (`kit-default` = its
default values, `kit-fast` = speed 0.6, turn gain 4, turn limit 2, edge margin 0.08, alignment floor 0.5), the two
kit walkers driven by the organiser's built-in tactics, and a duck that only holds its stance.
W-L-D is from the point of view of the fighter named in the column.

### Exhibition ring (0.5 m)

Radius 0.5 m, 30 s bouts, seeds [101, 102, 103, 104, 105], both starting sides.

| Opponent | team42-fighter W-L-D | rookie-starter W-L-D |
|---|---|---|
| rookie-starter | 2-3-5 | 1-1-8 |
| kit-default | 3-2-5 | 5-0-5 |
| kit-fast | 3-1-6 | 3-2-5 |
| alpha+pressure | 4-2-4 | 0-0-10 |
| alpha+counter | 7-3-0 | 0-0-10 |
| alpha+chase | 5-4-1 | 0-2-8 |
| velstand+pressure | 2-2-6 | 0-0-10 |
| velstand+counter | 3-4-3 | 0-0-10 |
| hold | 0-0-10 | 0-10-0 |
| **Total** | **29-21-40** | **9-15-66** |
| Win rate | 32% | 10% |
| Loss rate | 23% | 17% |
| Bouts where it fell | 25/90 | 18/90 |

### Practice ring (1 m)

Radius 1.0 m, 30 s bouts, seeds [101, 102, 103, 104, 105], both starting sides.

| Opponent | team42-fighter W-L-D | rookie-starter W-L-D |
|---|---|---|
| rookie-starter | 1-1-8 | 0-0-10 |
| kit-default | 1-2-7 | 2-0-8 |
| kit-fast | 3-1-6 | 0-1-9 |
| alpha+pressure | 1-1-8 | 0-0-10 |
| alpha+counter | 1-4-5 | 0-0-10 |
| alpha+chase | 2-2-6 | 0-0-10 |
| velstand+pressure | 0-0-10 | 0-0-10 |
| velstand+counter | 4-2-4 | 0-0-10 |
| hold | 0-0-10 | 0-0-10 |
| **Total** | **13-13-64** | **2-1-87** |
| Win rate | 14% | 2% |
| Loss rate | 14% | 1% |
| Bouts where it fell | 36/90 | 15/90 |

Reading the tables:

- Against the five opponents driven by the organiser's built-in tactics, on the 0.5 m ring, we score 21-15-14 and
  the starter 0-2-48. This is where our extra wins come from.
- Against the three sumo fighters built with the kit (`rookie-starter`, `kit-default`, `kit-fast`), the closest
  thing we have to tournament opponents, we score 8-6-16 and the starter 9-3-18: **no advantage there**.
- Against the motionless duck the starter loses all 10 bouts on the 0.5 m ring; we draw all 10, on both rings.
- On the 1 m ring most bouts end in a draw for every fighter.

Raw bouts: `results/heldout_r0.5.json`, `results/heldout_r1.0.json`.

## 5. Design rounds, including what did not work

580 bouts on seeds 1–6, core pool of five opponents (`rookie-starter`, `kit-default`, `kit-fast`, `alpha+pressure`,
`hold`), 0.5 m ring unless noted. Raw data in `results/design/`, variant definitions in `experiments/` (run them with `PYTHONPATH=.`).
Rounds use different seeds, so compare rows only within the same seeds.

| Variant | What changed | Seeds | Bouts | W-L-D | Bouts where it fell |
|---|---|---|---|---|---|
| `rookie-starter` | kit baseline | 1–2 | 20 | 5-2-13 | not logged |
| `a_rookie_port` | same values in our composer | 1–2 | 20 | 4-5-11 | not logged |
| `b_fastturn` | yaw limit 2.5 | 1–2 | 20 | 4-6-10 | not logged |
| `c_fast` | + speed 0.7 | 1–2 | 20 | 9-6-5 | not logged |
| `d_pushthrough` | + no retreat while the opponent is nearer the edge | 1–2 | 20 | 9-6-5 | not logged |
| `e_flank` | + approach from the centre side | 1–2 | 20 | 7-2-11 | not logged |
| `f_brake45` | spin in place + edge brake, speed 0.45 | 1–2 | 20 | 6-3-11 | 10 |
| `g_brake60` | same, speed 0.6 | 1–4 | 40 | 19-9-12 | 21 |
| `h_brake75` | same, speed 0.75 | 1–2 | 20 | 7-6-7 | 14 |
| `i_brake60_flank` | g + flank approach | 1–2 | 20 | 6-7-7 | 14 |
| `j_brake60_wide` | g + narrower cone (0.4), brake 0.28 m | 1–2 | 20 | 4-12-4 | 14 |
| `k_bull35` | g + walk round and push a fallen opponent, speed 0.35 | 3–4 | 20 | 8-8-4 | 10 |
| `l_bull50` | same, speed 0.5 | 3–4 | 20 | 8-5-7 | 9 |
| `m_stand` | g + stand clear of a fallen opponent | 3–6 | 40 | 16-8-16 | 10 |
| **`n1_selfdown`** | **m + zero command when we are down = final fighter** | 3–6 | 40 | 16-10-14 | 10 |
| `n2_cone15` | n1 + wider cone (1.5) | 3–4 | 20 | 6-4-10 | 7 |
| `n3_cone30` | n1 + cone 3.0 | 3–4 | 20 | 4-6-10 | 7 |
| `n4_cone15_brake12` | n2 + brake 0.12 m | 3–4 | 20 | 6-4-10 | 7 |
| `p1_push45` | n1 + push a fallen opponent straight, speed 0.45 | 3–6 | 40 | 16-12-12 | 20 |
| `p2_push45_stab` | p1 + zero command when tilted over 25° | 3–4 | 20 | 9-5-6 | 9 |
| `p3_stand_stab` | n1 + zero command when tilted over 25° | 3–4 | 20 | 8-6-6 | 5 |
| `p4_push45_stab_s50` | p2 at speed 0.5 | 3–4 | 20 | 6-6-8 | 10 |
| `q_stand_early` | n1, opponent counted as down at 0.8 | 5–6 | 20 | 5-5-10 | 7 |
| `m_stand` (1 m ring) | | 3–4 | 20 | 2-4-14 | 9 |
| `p1_push45` (1 m ring) | | 3–4 | 20 | 2-2-16 | 14 |

What we learned from the failures:

- **Speed has a sweet spot.** 0.45 wins less, 0.75 falls more (14 of 20 bouts).
- **Flanking did not pay** in the 0.5 m ring: first contact happens after about one second, before any manoeuvre.
- **Pushing a fallen duck made us trip.** The pushing variants fell about twice as often as the standing one
  (`p1_push45` 20 of 40 bouts, `m_stand` 10 of 40, same seeds) without winning more.
- **Our port of the starter does not reproduce the starter bout for bout** (4-5-11 against 5-2-13 with the same
  values): contact dynamics are chaotic, tiny numerical differences change outcomes. A 20-bout round cannot
  separate close variants, which is why the final comparison uses separate seeds and more bouts.

## 6. Limits

- **No learning in the loop.** The walker is frozen and the tactical layer is hand-designed from measurements,
  not trained. There was no GPU sumo environment in the kit and one day was too short to build one.
- **We cannot finish a fallen opponent.** Against a duck that simply holds its stance we never won a bout.
- **Falls still decide many bouts**, and we have no recovery once down: we only avoid sliding out. Walking at 0.6
  makes us fall more often than the starter (25 against 18 bouts on the 0.5 m ring, 36 against 15 on the 1 m ring).
- **Sideways shoves beat us** when we are spinning on the spot next to the opponent.
- **Laptop-scale evidence.** Scores come from our machine with the kit's pinned dependencies; official results
  depend on the organiser's runner, ring size and rules.

## 7. Reproduce

```sh
git clone --branch v0.2.0 --depth 1 https://github.com/picsoung/duckfight-sumo.git
git clone https://github.com/mk-techi/duckfight-team42.git
cd duckfight-sumo && uv sync --locked && cd ../duckfight-team42
RUN="uv run --project ../duckfight-sumo python"

$RUN make_opponents.py --kit ../duckfight-sumo          # rebuilds opponents/ from the kit
$RUN fighter.py --params params/team42.json --output /tmp/rebuilt.onnx   # same bytes as policies/team42-fighter.onnx
$RUN selftest.py policies/team42-fighter.onnx
uv run --project ../duckfight-sumo duckfight validate policies/team42-fighter.onnx

$RUN probe_walker.py                                    # walker measurements
$RUN evalpool.py policies/team42-fighter.onnx opponents/rookie-starter.onnx \
     --opponents all --seeds 101 102 103 104 105 --radius 0.5 --output results/heldout_r0.5.json
$RUN report.py results/heldout_r0.5.json                # the tables above
$RUN trace_cmd.py policies/team42-fighter.onnx rookie-starter --seed 101   # one bout, step by step
```

180 bouts take 7 to 9 minutes on 2 CPU cores. No GPU is needed.

## 8. Files

| Path | Content |
|---|---|
| `policies/team42-fighter.onnx` | The submitted fighter. SHA-256 `9def5b8d4c9ea0f5f5bd14d1df6f6aaf9eada1a3b6b8f7408c0d98616b68a8b9` |
| `params/team42.json` | Its commander parameters |
| `fighter.py` | Commander and ONNX composer (also exports the commander alone for inspection) |
| `probe_walker.py`, `probe_pose.py` | Walker measurements |
| `evalpool.py`, `common.py`, `report.py` | Evaluation against the opponent pool, fall logging, Markdown tables |
| `trace.py`, `trace_cmd.py` | One bout step by step, with the commands our commander sends |
| `selftest.py` | Rule checks on the commander without physics |
| `make_opponents.py` | Rebuilds the kit-derived opponents |
| `experiments/` | Parameters of every variant tried, round by round |
| `results/` | Raw JSON of every measurement and bout |

## Team note

```text
Team name: 42
Team captain / contact: mk-techi (GitHub)
Policy filename: team42-fighter.onnx
Policy SHA-256: 9def5b8d4c9ea0f5f5bd14d1df6f6aaf9eada1a3b6b8f7408c0d98616b68a8b9
Policy contract: sumo_v1
Walking policy used: alpha_walking.onnx (kit v0.2.0, frozen)

Strategy: walk at the fastest command that still goes straight, spin on the spot with commands above the
walker's dead zone, brake before the ring edge unless the opponent is in front and nearer the edge,
keep clear of a fallen opponent, send a zero command if we fall.
What we changed during the hackathon: everything in this repository.

Practice ring radius / bout limit: 0.5 m and 1 m / 30 s
Opponent files and tactics: rookie-starter, kit-default, kit-fast, alpha_walking (pressure, counter, chase),
  velstand (pressure, counter), hold
Design seeds: 1-6
Separate test seeds: 101-105
Test wins / losses / draws / faults / voids: 0.5 m: 29 / 21 / 40 / 0 / 0; 1 m: 13 / 13 / 64 / 0 / 0
Computer / Python / MuJoCo / ONNX Runtime versions: Linux x86_64 cloud VM, 2 CPU cores (no GPU) / Python 3.12.3 / MuJoCo 3.10.0 / ONNX Runtime 1.24.4 / NumPy 2.4.1
```

## Credits and licences

- Starter kit, simulator, referee and example composer: [DuckFightClub sumo kit](https://github.com/picsoung/duckfight-sumo) v0.2.0, Apache-2.0.
- The fighter embeds the **Alpha Walking** policy from `pollen-robotics/microduck-policies` (Apache-2.0), unchanged.
- Our code is released under Apache-2.0 (`LICENSE`).
- Built with Claude Code.
