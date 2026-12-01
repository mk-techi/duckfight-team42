"""Evaluate fighters against a pool of opponents, both starting sides, several seeds."""
import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

from common import ALPHA, VELSTAND, bout, make_rules
from duckfight.policy import PolicySpec

KIT = Path(__file__).resolve().parent / "opponents"


def opponent_pool():
    """name -> PolicySpec. Built-in tactics use the organiser's locomotion_v1 commanders."""
    pool = {
        "rookie-starter": PolicySpec(str(KIT / "rookie-starter.onnx")),
        "kit-default": PolicySpec(str(KIT / "kit-default.onnx")),
        "kit-fast": PolicySpec(str(KIT / "kit-fast.onnx")),
        "alpha+pressure": PolicySpec(str(ALPHA), "pressure"),
        "alpha+counter": PolicySpec(str(ALPHA), "counter"),
        "alpha+chase": PolicySpec(str(ALPHA), "chase"),
        "velstand+pressure": PolicySpec(str(VELSTAND), "pressure"),
        "velstand+counter": PolicySpec(str(VELSTAND), "counter"),
        "hold": PolicySpec("hold", "idle"),
    }
    return pool


CORE = ["rookie-starter", "kit-default", "kit-fast", "alpha+pressure", "hold"]


def _job(job):
    fighter, opp_name, spec_b, radius, time_limit, seed, side = job
    w, reason, elapsed, metrics = bout(PolicySpec(fighter), spec_b, make_rules(radius, time_limit), seed, side)
    return {"fighter": fighter, "opponent": opp_name, "seed": seed, "side": side, "radius": radius,
            "winner": w, "reason": reason, "elapsed": round(elapsed, 3), "contact_s": metrics.get("contact_seconds"),
            "me_fell": metrics["a_min_up"] < 0.5, "opp_fell": metrics["b_min_up"] < 0.5}


def run(fighters, names, seeds, radius=0.5, time_limit=30.0, workers=2, extra=None):
    pool = opponent_pool()
    pool.update(extra or {})
    jobs = [(str(f), n, pool[n], radius, time_limit, s, side)
            for f in fighters for n in names for s in seeds for side in (0, 1)]
    with Pool(workers) as p:
        rows = p.map(_job, jobs, chunksize=1)
    return rows


def summarise(rows):
    out = {}
    for r in rows:
        key = (Path(r["fighter"]).stem, r["opponent"])
        s = out.setdefault(key, {"W": 0, "L": 0, "D": 0, "fault": 0, "me_fell": 0, "opp_fell": 0})
        s["me_fell"] += bool(r.get("me_fell")); s["opp_fell"] += bool(r.get("opp_fell"))
        if r["reason"] in ("policy_fault", "simulation_fault"):
            s["fault"] += 1
        if r["winner"] == 0:
            s["W"] += 1
        elif r["winner"] == 1:
            s["L"] += 1
        else:
            s["D"] += 1
    return out


def table(rows):
    s = summarise(rows)
    fighters = sorted({k[0] for k in s})
    lines = []
    for f in fighters:
        tot = {"W": 0, "L": 0, "D": 0, "me_fell": 0, "opp_fell": 0}
        cells = []
        for (ff, opp), v in s.items():
            if ff != f:
                continue
            cells.append(f"{opp}: {v['W']}-{v['L']}-{v['D']}")
            for k in tot:
                tot[k] += v[k]
        n = tot["W"] + tot["L"] + tot["D"]
        lines.append(f"{f:22s} TOTAL W-L-D {tot['W']}-{tot['L']}-{tot['D']} (win {tot['W']/n:.0%}, score {(tot['W']+0.5*tot['D'])/n:.2f}, I fell {tot['me_fell']}/{n}, opp fell {tot['opp_fell']}/{n}) | " + " | ".join(cells))
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fighters", nargs="+", type=Path)
    ap.add_argument("--opponents", nargs="+", default=CORE)
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2])
    ap.add_argument("--radius", type=float, default=0.5)
    ap.add_argument("--time-limit", type=float, default=30.0)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2, help="parallel bouts (default: all CPU cores)")
    a = ap.parse_args()
    names = list(opponent_pool()) if a.opponents == ["all"] else a.opponents
    t = time.time()
    rows = run([f.resolve() for f in a.fighters], names, a.seeds, a.radius, a.time_limit, workers=a.workers)
    print(table(rows))
    print(f"{len(rows)} bouts in {time.time()-t:.0f}s", file=sys.stderr)
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps({"radius": a.radius, "time_limit": a.time_limit, "seeds": a.seeds,
                                        "summary": {f"{k[0]} vs {k[1]}": v for k, v in summarise(rows).items()},
                                        "bouts": [{**r, "fighter": Path(r["fighter"]).name} for r in rows]}, indent=1))
