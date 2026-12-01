import json, sys
from multiprocessing import Pool
from pathlib import Path
from common import ALPHA
from probe_walker import run

z4, z6 = [0.0] * 4, [0.0] * 6
cmds = [[0, 0, 1.0], [0, 0, 1.2], [0, 0, 2.0], [0, 0, 3.0], [0.1, 0, 1.0], [0.2, 0, 1.5], [0.3, 0, 2.0], [0.45, 0, 2.0],
        [0.1, 0, 0], [0.2, 0, 0], [1.0, 0, 0], [0, 0.6, 0], [0.45, 0.4, 0], [0.6, 0, 1.5], [0.6, 0.1, 0.1], [0.05, 0, 2.0]]
jobs = [(str(ALPHA), c, z4, z6, 1) for c in cmds]
for i in range(6):
    for v in (0.3, -0.3):
        b = list(z6); b[i] = v
        jobs.append((str(ALPHA), [0.45, 0, 0], z4, b, 1))
for i in range(4):
    for v in (0.5, -0.5):
        h = list(z4); h[i] = v
        jobs.append((str(ALPHA), [0.45, 0, 0], h, z6, 1))
with Pool(2) as pool:
    rows = pool.map(run, jobs)
for r in rows:
    print(f"cmd={r['cmd']} head={r['head']} body={r['body']} -> fwd {r['v_forward']:+.2f} left {r['v_left']:+.2f} yaw {r['yaw_rate']:+.2f} z {r['trunk_z_mean']:.3f} min_up {r['min_up']:.2f} {'FELL' if r['fell'] else ''}")
Path("results/walker_probe_pose.json").write_text(json.dumps(rows, indent=1))
