"""Rebuild the three kit-derived sumo opponents used in our evaluation pool.

Run with the kit's environment, giving the path of the DuckFightClub kit checkout (v0.2.0):
    uv run --project ../duckfight-sumo python make_opponents.py --kit ../duckfight-sumo
"""
import argparse
import shutil
import sys
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--kit", type=Path, required=True)
a = ap.parse_args()
sys.path.insert(0, str(a.kit.resolve()))
from examples.make_fighter import compose  # noqa: E402  (the kit's own example composer)

out = Path(__file__).resolve().parent / "opponents"
out.mkdir(exist_ok=True)
walker = a.kit / "src/duckfight/assets/baselines/alpha_walking.onnx"
shutil.copyfile(a.kit / "examples/baselines/rookie-starter.onnx", out / "rookie-starter.onnx")
for name, kw in {
    # make_fighter.py defaults
    "kit-default": dict(speed=0.45, edge_margin=0.12, turn_gain=3.0, turn_limit=2.0, alignment_floor=1.0),
    # an aggressive hand-tuned variant inside the kit's allowed ranges
    "kit-fast": dict(speed=0.6, edge_margin=0.08, turn_gain=4.0, turn_limit=2.0, alignment_floor=0.5),
}.items():
    path = out / f"{name}.onnx"
    path.unlink(missing_ok=True)
    compose(walker, path, kw.pop("speed"), **kw)
    print(path)
