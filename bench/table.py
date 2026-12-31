#!/usr/bin/env python3
"""The best of each program's runs, side by side: called by run.sh."""
import glob
import os
import sys

best, answers, names = {}, {}, []
programs = sys.argv[2:]
for path in sorted(glob.glob(os.path.join(sys.argv[1], "*.*"))):
    program = os.path.basename(path).split(".")[0]
    for line in open(path, encoding="utf-8"):
        name, ns, answer = line.split()
        if name not in names:
            names.append(name)
        key = (name, program)
        best[key] = min(best.get(key, 1e18), float(ns))
        answers.setdefault(name, {})[program] = answer


def shown(name, ns):
    if ns is None:
        return "-"
    size = int(name.split("-")[1])
    return f"{ns:.0f} ns" if size <= 1024 else f"{size * 1000 / ns:.0f} MB/s"


print(f"{'':22}" + "".join(f"{p:>12}" for p in programs))
for name in names:
    print(f"{name:22}" + "".join(f"{shown(name, best.get((name, p))):>12}" for p in programs), end="")
    print("   answers differ: " + str(answers[name]) if len(set(answers[name].values())) > 1 else "")
