# Team 42 — DuckFightClub sumo fighter

Physical AI Builders Day — Paris, 1 December 2026 · Track 1 (DuckFightClub: MicroDuck Sumo Challenge).

Work in progress, pushed step by step during the hackathon. Built with Claude Code (AI assistance for code and experiments).

So far:
- `probe_walker.py`, `probe_pose.py` — what the frozen Alpha walker really does for each command (`results/walker_probe*.json`).
- `fighter.py` — our sumo commander + the walker composed into one self-contained ONNX.
- `evalpool.py` — bouts against a pool of opponents, both starting sides, several seeds.
- `results/design/` — raw results of every design round (seeds 1–4), including the ideas that did not work.

Final fighter, held-out evaluation and full write-up are coming in the next commits.
