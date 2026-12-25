"""The red fox in its winter fur, and what it does during its visit. Built on critter.py, no downloaded model."""
import math
import os
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from critter import Critter, Walk, curve, drift, keys, smooth  # noqa: E402
from hare import step, waves  # noqa: E402

NAME = "fox"
FILL, GONE = 14.0, 28.7               # seconds: snow begins to fill the tracks, and the last trace is gone
PRINT = (.085, .062)                  # length and width of a paw print
FINE = [(-8, 8, 5.2, 10.6, .010), (-9, 9, 10.55, 17.5, .03)]    # pieces of ground: x, x, y, y, cell


class Fox(Critter):
    CELL, SOFT, THIN = .0045, .012, .00017
    MIDDLE = .27
    TRUNK = [("Pelvis", (-.215, .278), (-.12, .280), .046, .052, .86, .05), ("Loin", (-.12, .280), (.01, .270), .052, .057, .82, .05),
             ("Chest", (.01, .268), (.135, .260), .061, .062, .76, .05), ("Withers", (.0, .302), (.125, .308), .030, .034, .8, .05),
             ("Breast", (.135, .258), (.185, .262), .056, .040, .8, .05)]
    NECK = dict(line=((.150, .285), (.262, .372)), parts=[("Neck", (.150, .280), (.215, .335), .050, .042, .85, .045),
                                                         ("Nape", (.215, .335), (.268, .374), .042, .034, .88, .04)])
    HEAD = [("Head", (.268, 0, .380), (.312, 0, .383), .035, .031, .98, .025), ("Cheek", (.285, .020, .366), (.312, .016, .366), .022, .017, 1, .02),
            ("Brow", (.310, .010, .390), (.335, .008, .381), .018, .013, 1, .016),
            ("Muzzle", (.322, 0, .370), (.392, 0, .357), .0215, .0105, .92, .020), ("Jaw", (.312, 0, .357), (.376, 0, .347), .014, .0075, .9, .014)]
    EARS = dict(line=((.272, .025, .405), (.266, .038, .467)), r=(.0205, .0165, .0035), flat=.34, melt=.010)
    TAIL = dict(root=(-.232, .290), long=.37, r=(.017, .016, .018, .018, .016, .012, .006), down=38, curl=-4, melt=.003)
    FRONT = dict(blade=(.085, .312), joint=(.158, .238), mid=(.100, .168), low=(.122, .064), ball=(.132, .017), toe=(.026, -.005), wide=.044, side=.036,
                 r=(.030, .036, .024, .0165, .0135, .0135, .0175, .0125), flat=(.55, .62, .8), melt=(.035, .012, .008), out=.12,
                 roll=.75, lift=.055, fold=1.25, swing=.5)
    HIND = dict(blade=(-.160, .300), joint=(-.178, .270), mid=(-.105, .190), low=(-.232, .110), ball=(-.200, .017), toe=(.026, -.005), wide=.040, side=.036,
                r=(.046, .052, .031, .017, .0125, .0135, .0170, .0125), flat=(.65, .60, .72), melt=(.035, .012, .008), out=.10, seat=(.045, .03, .030),
                roll=.70, lift=.045, fold=.85, swing=.5)
    EYE, EYE_SIZE = (.330, .017, .3835), .0062
    NOSE = (.4025, 0, .3585, .0085)
    IRIS = ((.004, .003, .002), (.16, .075, .012), (.10, .045, .008), (.004, .003, .002))
    UNDER, PALE_WOOL, SNOW = .55, np.array([.30, .27, .25]), .35
    # Beginning of the name: length, direction (forward, left, up), how dense
    HAIR = (("Pelvis", (.040, (-1, 0, -.45), 1)), ("Loin", (.040, (-1, 0, -.45), 1)), ("Chest", (.042, (-1, 0, -.5), 1)), ("Withers", (.042, (-1, 0, -.3), 1)),
            ("Breast", (.046, (-.5, 0, -1), 1)), ("Neck", (.046, (-1, 0, -.6), 1)), ("Nape", (.036, (-1, 0, -.5), 1.2)), ("Head", (.013, (-1, 0, .1), 2)),
            ("Cheek", (.026, (-1, 0, -.35), 2)), ("Brow", (.007, (-1, 0, .3), 2.5)), ("Muzzle", (.0045, (-1, 0, .05), 3.5)), ("Jaw", (.007, (-1, 0, -.3), 3)),
            ("Ear", (.010, "along", 2.5)), ("Tail0", (.050, "along", 2.0)), ("Tail5", (.066, "along", 3.4)), ("Tail", (.082, "along", 3.2)),
            ("FL0", (.036, (-.6, 0, -1), 1)), ("FR0", (.036, (-.6, 0, -1), 1)), ("FL1", (.030, (-.5, 0, -1), 1)), ("FR1", (.030, (-.5, 0, -1), 1)),
            ("HL0", (.040, (-.8, 0, -1), 1)), ("HR0", (.040, (-.8, 0, -1), 1)), ("HL1", (.034, (-.6, 0, -1), 1)), ("HR1", (.034, (-.6, 0, -1), 1)),
            ("HLback", (.034, (-.6, 0, -1), 1)), ("HRback", (.034, (-.6, 0, -1), 1)), ("FL2", (.015, "along", 1.5)), ("FR2", (.015, "along", 1.5)),
            ("HL2", (.020, "along", 1.4)), ("HR2", (.020, "along", 1.4)), ("", (.0095, "along", 2)))

    def lengths(self):
        return 1 + .25 * step(-.3, -.9, self.n[:, 2]) * self.part("Chest", "Loin", "Breast")

    def tint(self, q, w, n, own):
        """Colour of the tips: orange-red back, paler flanks, white throat, belly and tail tip, black socks and backs of the ears."""
        def part(*starts):
            return w[:, [m.startswith(starts) for m in self.names]].sum(1)

        f, l, u = q.T
        wave = waves(q, .06, 21) * .5 + waves(q, .02, 22) * .3 + .5 * own
        red, dark, pale = np.array([.68, .140, .018]), np.array([.42, .072, .010]), np.array([.68, .27, .09])
        white, black = np.array([.74, .70, .64]), np.array([.022, .018, .017])
        c = np.tile(red, (len(q), 1))

        def mix(amount, colour):
            nonlocal c
            c = c + (np.array(colour) - c) * np.clip(amount, 0, 1)[:, None]

        mix(.55 * step(.30, .345, u + .012 * wave) * part("Pelvis", "Loin", "Chest", "Withers", "Neck", "Nape"), dark)
        mix(.75 * step(.275, .225, u + .02 * wave) * part("Pelvis", "Loin", "Chest", "HL0", "HR0", "FL0", "FR0"), pale)
        mix(.12 + .15 * wave, pale * .9)
        mix(step(-.45, -.8, n[:, 2] + .12 * wave) * part("Loin", "Chest", "Pelvis"), white)
        throat = part("Breast", "Neck", "Nape")
        mix(throat * step(.0, -.55, n[:, 2] - .7 * step(.18, .10, u - .2) + .15 * wave), white)
        head = part("Head", "Cheek", "Brow", "Muzzle", "Jaw")
        low = step(.364, .354, u - .10 * (f - .33) + .002 * wave)
        mix(head * low, white)
        mix(part("Jaw"), white)
        mix(.8 * part("Muzzle") * step(.012, .018, np.abs(l)) * step(.374, .362, u), white)
        mix(.6 * part("Muzzle") * np.exp(-((f - .352) / .012) ** 2) * step(.006, .012, np.abs(l)) * step(.36, .366, u), black)    # the dark mark before the eye
        mix(step(self.NOSE[3] * 1.35, self.NOSE[3], np.linalg.norm(q - self.NOSE[:3], axis=1)), [.010, .009, .010])
        ears = part("EarA", "EarB")
        back = step(-.15, .15, n[:, 1])                            # Blender's +y is behind it
        mix(ears * step(.418, .435, u + .003 * wave) * back, black)
        mix(ears * (1 - back) * .8, white * .8)
        fore, hind = part("FL2", "FR2", "FL3", "FR3", "FL4", "FR4", "FL5", "FR5"), part("HL3", "HR3", "HL4", "HR4", "HL5", "HR5")
        mix(fore * step(.150, .105, u + .012 * wave), black)
        mix(hind * step(.125, .080, u + .012 * wave) * step(-.6, .2, n[:, 1] * -1 + .3), black)
        tail = part("Tail")
        mix(tail * (.35 + .25 * wave) * step(-.27, -.40, f), dark * .6)
        along = np.linalg.norm(q - (self.TAIL["root"][0], 0, self.TAIL["root"][1]), axis=1) / self.TAIL["long"]
        mix(tail * step(.66, .76, along + .06 * wave), white)
        for s in (1, -1):
            mix(step(self.EYE_SIZE * 1.9, self.EYE_SIZE * 1.3, np.linalg.norm(q - self.eye * (1, s, 1), axis=1)), black)
        return c * (1 + .10 * wave)[:, None]


TROT = (.76, .44, (0, .5, .5, 0), .55)       # stride, share on the ground, beginning of FL FR HL HR in the cycle, how far apart the feet are
WALK = (.62, .62, (.22, .72, 0, .5), .75)
S1, LEAP = -1.55, 1.30                       # x where it stops and listens, metres of the leap
LINE = curve([(-9.4, 8.35), (-6.6, 8.15), (-3.7, 7.85), (-1.6, 7.60), (.4, 7.55), (2.6, 7.75), (4.8, 7.95), (7.2, 8.35), (9.5, 8.9)])


def visit(animal, height):
    """The whole visit: bones and places of 900 frames, prints, bursts of snow, and a report."""
    w = Walk(animal, LINE, height, .050, 17)
    w.begin(w.at_x(-7.75))
    a = w.go(.75, w.at_x(S1), 1.75, TROT, quick=0, slow=1.0, seed=3)          # comes, stops and listens
    jump = a + 4.05                                                           # the hind feet leave the snow
    air = .62
    land = jump + air
    base = w.at_x(S1)
    w.s = np.where(w.t > jump - .10, base + LEAP * np.clip((w.t - jump + .10) / (air + .16), 0, 1) ** 1.12, w.s)
    end = base + LEAP
    for i in (0, 1):
        w.step(i, jump - .13 + .02 * i, land - jump + .13 - .01 * i, end + animal.base(i)[0] + (.075, .035)[i], None, "leap")
    for i in (2, 3):
        w.step(i, jump + .015 * (i - 2), air + .11 + .03 * (i - 2), end + animal.base(i)[0] + (.085, .13)[i - 2], None, "leap")
    dig = land + .55
    up = land + 2.0                                                           # the head comes up again
    for i, t in ((2, up + .15), (3, up + .5), (0, up + .75), (1, up + 1.05)):
        w.step(i, t, .24, w.stand(i, end)[0])
    leave = up + 3.0
    b = w.go(leave, w.at_x(4.15), 1.65, TROT, quick=.6, slow=.9, seed=5)      # stops once more and looks back
    c = b + 2.1
    w.go(c, w.at_x(8.0), 1.80, TROT, quick=.6, slow=.6, seed=6)
    speed_z, floor = 9.81 * air / 2 + .06 / air, -.085

    def hop(t):
        """Height of the body: crouches, pushes off, flies, and is caught by the snow."""
        if t < jump - .62:
            return keys(t, (jump - 1.9, 0), (jump - 1.2, -.025))
        if t < jump - .20:
            return keys(t, (jump - .62, -.025), (jump - .22, floor))
        if t < jump:
            u = (t - jump + .20) / .20
            return floor + (.045 - floor) * u ** 2.0
        if t < land:
            u = t - jump
            return .045 + speed_z * u - 4.905 * u * u
        low = .045 + speed_z * air - 4.905 * air * air
        return keys(t, (land, low), (land + .16, -.05), (up - .1, -.035), (up + .5, .0))

    def act(t, v):
        s = float(np.interp(t, w.t, w.s))
        trot = float(smooth(v / 1.3)) if not jump - .3 < t < land + .3 else 0.
        phase = 2 * math.pi * s / TROT[0]
        slow, small = drift(t, 5, 1.1), drift(t, 6, .35)
        q = {}
        q["z"] = hop(t) + trot * (.010 * math.sin(2 * phase + .6) - .006)
        q["pitch"] = trot * .012 * math.sin(2 * phase + 1.8) + math.radians(
            keys(t, (jump - .7, 0), (jump - .25, 5), (jump - .02, 34), (jump + .16, 24), (jump + .36, -14), (land - .02, -50), (land + .12, -34), (dig, -22),
                 (up - .1, -20), (up + .4, 0)))
        q["shift"] = keys(t, (jump - .7, 0), (jump - .25, -.045), (jump, .02), (jump + .1, 0))
        q["arch"] = math.radians(keys(t, (jump - .7, 0), (jump - .25, 14), (jump, -14), (jump + .25, 10), (land, 16), (land + .5, 12), (up + .3, 0)))
        q["roll"] = trot * .02 * math.sin(phase)
        q["bend"] = trot * .05 * math.sin(phase + .5) + keys(t, (dig, 0), (dig + .2, 1), (up - .2, 1), (up, 0)) * .10 * math.sin(6.283 * 1.6 * t)
        # Listens with its head low, turning it on one side and then on the other
        listen = keys(t, (a - .5, 0), (a + .4, 1), (jump - .5, 1), (jump, 0))
        buried = keys(t, (land - .22, 0), (land + .02, 1), (up - .10, 1), (up + .35, 0))
        look = keys(t, (up + 1.5, 0), (up + 1.85, 1), (leave - .5, 1), (leave, 0))             # towards the viewer
        behind = keys(t, (b - .1, 0), (b + .45, 1), (c - .5, 1), (c - .05, 0))
        q["neck"] = math.radians(-24 * trot + listen * (-30 + 5 * slow) - 52 * buried * (1 + .10 * math.sin(6.283 * 2.3 * t)) + 6 * look + 8 * behind + 2.5 * slow
                                 + keys(t, (jump - .3, 0), (jump, 14), (jump + .3, -5), (land, 0)))
        q["head"] = math.radians(-5 * trot + listen * (-24 + 5 * small) - 68 * buried + keys(t, (jump - .3, 0), (jump, -8), (jump + .3, -34), (land, 0)) + 2 * slow - 3)
        q["headroll"] = math.radians(keys(t, (a + .8, 0), (a + 1.05, 21), (a + 1.9, 21), (a + 2.15, -17), (a + 3.0, -17), (a + 3.25, 6), (jump - .3, 0)))
        shake = keys(t, (up + .45, 0), (up + .60, 1), (up + .95, 1), (up + 1.25, 0))
        q["headroll"] += shake * math.radians(30) * math.sin(6.283 * 5.2 * t)
        q["neckyaw"] = -.42 * look - .52 * behind + .05 * slow + shake * .10 * math.sin(6.283 * 5.2 * t + 1)
        q["headyaw"] = -.62 * look - .80 * behind + .10 * small * (1 - trot) + listen * .22 * keys(t, (a + 1.9, 1), (a + 2.2, -1))
        back = .5 * trot + .9 * buried + .8 * shake + keys(t, (jump, 0), (jump + .2, .7), (land, .7), (land + .1, 0))
        flick = math.exp(-((t - b - 1.3) / .07) ** 2)
        q["ears"] = (back * .8 - .18 * listen + .8 * flick, back * .8 - .18 * listen + .25 * drift(t, 8, .6) * (1 - trot))
        q["tail"] = 42 - 26 * trot - 14 * listen + 4 * slow - 34 * buried + keys(t, (jump - .3, 0), (jump, 26), (jump + .3, -48), (land, -30), (land + .5, 0))
        q["curl"] = -4 + 2.5 * trot - 5 * buried + 1.5 * math.sin(2 * phase + 2.5) * trot
        q["sway"] = .10 * trot * math.sin(phase + 1) + (.22 * slow + .5 * buried * math.sin(6.283 * 1.1 * t)) * (1 - trot) + .3 * shake * math.sin(6.283 * 2.6 * t)
        # In the leap the body carries the feet: pushed back, then drawn up, then the front ones reach for the snow
        u = (t - jump) / air
        front = float(smooth((t - jump + .13) / .13) * (1 - smooth((u - .72) / .28)))
        rear = float(smooth((t - jump) / .12) * (1 - smooth((u - .80) / .36)))
        q["carry"] = [(front, keys(u, (-.2, .02), (.25, .03), (.75, .10), (1, .10)), keys(u, (-.2, .05), (.25, .085), (.6, .07), (1, .0)), keys(u, (0, 1.2), (.5, .9), (.9, .1)))] * 2 + \
                     [(rear, keys(u, (0, -.12), (.35, -.05), (.8, .02), (1.1, .05)), keys(u, (0, .0), (.4, .085), (.9, .09), (1.1, .06)), keys(u, (0, .9), (.6, .6), (1.1, .1)))] * 2
        q["paw"] = {}
        for i, times in ((1, (dig, dig + .52, dig + .95)), (0, (dig + .26, dig + .74))):          # digs with its front feet
            for at in times:
                k = (t - at) / .24
                if 0 < k < 1:
                    q["paw"][i] = (.075 * math.sin(2 * math.pi * k), .045 * math.sin(math.pi * k))
        lift = keys(t, (a + 1.2, 0), (a + 1.5, 1), (a + 3.2, 1), (a + 3.4, 0))                    # listens with one foot in the air
        q["paw"].setdefault(1, (-.02 * lift, .055 * lift))
        q["lean"] = {1: (.9 * lift, 1.0 * lift)}
        return q

    bones, places = w.frames(act)
    prints = w.prints(*PRINT)
    x, y, d = w.place(end + .26)
    prints += [(x, y, d, .24, .17, .085, land), (x + .06, y - .03, d + .4, .19, .15, .05, dig + .5)]      # where the nose and the paws went in
    nose = (x, y, d)
    bursts = [(land + .01, *nose, 90, 1.5)] + [(t + .10, *nose, 22, 1.1) for t in (dig, dig + .26, dig + .52, dig + .74, dig + .95)] + [(up, *nose, 24, .8)]
    report = f"stops {a:.1f}, leaps {jump:.1f}, head up {up:.1f}, leaves {leave:.1f}, looks back {b:.1f}-{c:.1f}"
    return w, bones, places, np.array(prints), np.array(bursts), report


ANIMAL = Fox
