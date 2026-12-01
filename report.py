"""Turn evalpool JSON reports into the Markdown tables used in the README."""
import json
import sys
from pathlib import Path


def load(path):
    r = json.loads(Path(path).read_text())
    table = {}
    for b in r["bouts"]:
        f = Path(b["fighter"]).stem
        t = table.setdefault(f, {}).setdefault(b["opponent"], {"W": 0, "L": 0, "D": 0, "fell": 0, "n": 0})
        t["W" if b["winner"] == 0 else "L" if b["winner"] == 1 else "D"] += 1
        t["fell"] += bool(b.get("me_fell"))
        t["n"] += 1
    return r, table


def markdown(path, order=None):
    r, table = load(path)
    fighters = order or sorted(table)
    opponents = list(next(iter(table.values())))
    head = "| Opponent | " + " | ".join(f"{f} W-L-D" for f in fighters) + " |"
    lines = [head, "|---|" + "---|" * len(fighters)]
    tot = {f: {"W": 0, "L": 0, "D": 0, "fell": 0, "n": 0} for f in fighters}
    for o in opponents:
        cells = []
        for f in fighters:
            t = table[f][o]
            cells.append(f"{t['W']}-{t['L']}-{t['D']}")
            for k in tot[f]:
                tot[f][k] += t[k]
        lines.append(f"| {o} | " + " | ".join(cells) + " |")
    lines.append("| **Total** | " + " | ".join(f"**{tot[f]['W']}-{tot[f]['L']}-{tot[f]['D']}**" for f in fighters) + " |")
    lines.append("| Win rate | " + " | ".join(f"{tot[f]['W']/tot[f]['n']:.0%}" for f in fighters) + " |")
    lines.append("| Loss rate | " + " | ".join(f"{tot[f]['L']/tot[f]['n']:.0%}" for f in fighters) + " |")
    lines.append("| Bouts where it fell | " + " | ".join(f"{tot[f]['fell']}/{tot[f]['n']}" for f in fighters) + " |")
    return f"Radius {r['radius']} m, {r['time_limit']:.0f} s bouts, seeds {r['seeds']}, both starting sides.\n\n" + "\n".join(lines), tot


if __name__ == "__main__":
    for p in sys.argv[1:]:
        md, tot = markdown(p)
        print(md, "\n")
