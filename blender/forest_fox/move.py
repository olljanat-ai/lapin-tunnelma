"""The whole visit of the fox or the lynx as movement only, 900 frames. No rendering, under half a minute.

./tools/win/blender.ps1 blender/forest_fox/move.py --animal fox

Writes cache/motion.npz in the animal's own folder, and measures sliding feet, legs that are too short, and when it is seen.
"""
import importlib
import os
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:]
kind = args[args.index("--animal") + 1] if "--animal" in args else "fox"
home = os.path.join(here, "..", "forest_" + kind)
sys.path[:0] = [here, home]
one = importlib.import_module(kind)


def functions(folder, name):
    file = os.path.join(here, "..", folder, name)
    text = open(file, encoding="utf-8").read().rstrip()
    space = {"__file__": file, "__name__": "one"}
    exec(compile(text[:-len("main()")], file, "exec"), space)      # its functions, without running it
    return space


forest = functions("forest_hare", "forest.py")
height = forest["snow_height"]()
animal = one.ANIMAL(3000)
w, bones, body, prints, bursts, report = one.visit(animal, height)
os.makedirs(os.path.join(home, "cache"), exist_ok=True)
np.savez(os.path.join(home, "cache", "motion.npz"), bones=bones, body=body, prints=prints, bursts=bursts)
print(report)

# What the camera could see: any joint inside the picture (trees are not counted)
ends = np.array([[*animal.rest[i][k][[1, 0, 2]] * (1, -1, 1), 1] for i in range(len(animal.rest)) for k in (1, 2)])
which = np.repeat(np.arange(len(animal.rest)), 2)
where = np.einsum("fnij,nj->fni", bones[:, which].astype(float), ends)
inside = (np.abs(where[..., 0]) < (.5 / forest["forest"]["FOCAL"]) * where[..., 1] + .06).any(1)
seen = np.nonzero(inside)[0] + 1
print(f"in the picture {seen[0] / 30:.1f}-{seen[-1] / 30:.1f} s (frames {seen[0]}-{seen[-1]}), must be inside 31-870")
print("distance", where[seen - 1][..., 1].min().round(1), "to", where[seen - 1][..., 1].max().round(1), "m")
bad = sorted(((m, f) for m, f in w.worst if f in set(seen.tolist())), reverse=True)
print("a leg does not reach, cm:", [(round(m * 100, 1), f) for m, f in bad[:12]], "frames over 1 cm:", sum(m > .01 for m, _ in bad))
# With the trees: when is any joint really seen, and does the body walk through a branch?
far = functions("forest_bear", "stills.py")["route"]["way"].load()[1]
F, eye = forest["forest"]["FOCAL"] * 3840, float(forest["plain"](0, 0)) + forest["forest"]["EYE"]
u = (1920 + F * where[..., 0] / where[..., 1]).astype(int)
v = (2160 * forest["forest"]["HORIZON"] - F * (where[..., 2] - eye) / where[..., 1]).astype(int)
ok = (u >= -25) & (u < 3865) & (far[np.clip(v, 0, 2159), np.clip(u, 0, 3839)] > where[..., 1] - .3)
shown = np.nonzero(ok.any(1))[0] + 1
print(f"really seen, not behind a tree: frames {shown[0]}-{shown[-1]}")
rows, cols = np.mgrid[0:2160:2, 0:3840:2]
d = far[::2, ::2]
near = (d > 6) & (d < 19)
Y = d[near]
X, Z = (cols[near] + .5 - 1920) / F * Y, eye + (2160 * forest["forest"]["HORIZON"] - rows[near] - .5) / F * Y
above = Z - forest["plain"](X, Y)
keep = (above > .16) & (above < where[seen[0], :, 2].max() - body[seen[0], 2])
X, Y, half, gaps = X[keep], Y[keep], .3 * np.ptp(animal.q[:, 0]), []
for f in range(shown[0], shown[-1] + 1, 4):
    x, y, _, a = body[f - 1]
    along, side = (X - x) * np.cos(a) + (Y - y) * np.sin(a), -(X - x) * np.sin(a) + (Y - y) * np.cos(a)
    gap = np.hypot(np.maximum(np.abs(along) - half, 0), side)
    i = gap.argmin()
    gaps.append((round(float(gap[i]), 2), f, round(float(X[i]), 1), round(float(Y[i]), 1)))
print("nearest branch or stalk to the middle line of the body, m (gap, frame, x, y):", sorted(gaps)[:6])
ball = [animal.names.index(n + "5") for n in ("FL", "FR", "HL", "HR")]
feet = where[:, [2 * b for b in ball]]
slides, planted = [], np.zeros((900, 4), bool)
for i in range(4):
    for t0, t1, *_ in w.feet[i]:
        on = np.arange(max(int(np.ceil(t0 * 30)), 0), min(int(t1 * 30), 899) + 1)
        planted[on, i] = True
        on = on[(on + 1 >= seen[0]) & (on + 1 <= seen[-1])]
        if len(on) > 2:
            p = feet[on, i, :2]
            slides.append((round(float(np.linalg.norm(p - np.median(p, 0), axis=1).max()) * 1000), "FL FR HL HR".split()[i], int(on[0]) + 1))
slides.sort(reverse=True)
print(len(slides), "footfalls, slide mm: median", np.median([s[0] for s in slides]), "worst", slides[:8])
print("feet on the ground, frames with 0-4:", np.bincount(planted[seen - 1].sum(1), minlength=5).tolist())
jump = np.linalg.norm(np.diff(where, n=2, axis=0), axis=2).max(1)
top = np.argsort(-jump)[:12]
print("largest sudden changes of any joint, cm a frame:", [(int(f) + 2, animal.names[which[np.linalg.norm(np.diff(where[f:f + 3], n=2, axis=0), axis=2)[0].argmax()]], round(jump[f] * 100, 1)) for f in top])
print("snow above the soles while standing is about", round(w.sink * 100, 1), "cm;", len(prints), "prints, last seen", max((p[6], round(p[0], 1)) for p in prints if abs(p[0]) < .8 * p[1]))
