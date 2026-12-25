"""The Eurasian lynx in its pale winter fur, and what it does during its visit. Built on ../forest_fox/critter.py, no downloaded model."""
import math
import os
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "forest_fox"))
from critter import Critter, Walk, curve, drift, keys, smooth  # noqa: E402
from hare import step, waves  # noqa: E402

NAME = "lynx"
FILL, GONE = 16.0, 28.9               # seconds: snow begins to fill the tracks, and the last trace is gone
PRINT = (.115, .110)                  # length and width of a paw print: round and broad, without claws
FINE = [(-14, 11, 8.6, 13.2, .014), (-15, 11, 13.15, 18.5, .022)]


def cells(p, size, seed):
    """Spots: 1 in the middle of each, 0 between them."""
    g = p / size
    base, best = np.floor(g), np.full(len(p), 9.)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                c = base + (i, j, k)
                h = np.sin(c @ np.array([[127.1, 269.5, 113.5], [311.7, 183.3, 271.9], [74.7, 246.1, 124.6]]) + seed) * 43758.5453
                best = np.minimum(best, np.linalg.norm(g - c - (h - np.floor(h)), axis=1))
    return step(.42, .24, best)


def larger(parts, by, middle=(.350, 0, .592)):
    """The head was drawn too small: everything grows from the end of the neck. Works for (forward, left, up) places."""
    def grown(p):
        return tuple(m + (v - m) * by for v, m in zip(p, middle))
    return [(name, grown(a), grown(b), ra * by, rb * by, *rest) for name, a, b, ra, rb, *rest in parts]


class Lynx(Critter):
    CELL, SOFT, THIN = .0065, .018, .00021
    TUFT, SLIDE = 30, (.32, .085)
    SHADOW = (1.25, .9)
    MIDDLE = .47
    TRUNK = [("Pelvis", (-.290, .515), (-.17, .522), .080, .086, .82, .07), ("Loin", (-.17, .515), (.02, .485), .082, .088, .78, .07),
             ("Chest", (.02, .482), (.20, .472), .094, .092, .72, .07), ("Withers", (.03, .545), (.18, .545), .040, .045, .8, .07),
             ("Breast", (.20, .468), (.262, .478), .082, .060, .8, .07)]
    NECK = dict(line=((.225, .505), (.350, .592)), parts=[("Neck", (.225, .500), (.300, .555), .078, .068, .9, .06),
                                                         ("Nape", (.300, .555), (.358, .598), .068, .058, .94, .05)])
    HEAD = larger([("Head", (.362, 0, .603), (.408, 0, .602), .059, .050, 1, .035), ("Cheek", (.380, .036, .580), (.418, .026, .574), .034, .026, 1, .03),
                   ("Brow", (.420, .018, .617), (.442, .015, .607), .023, .017, 1, .022),
                   ("Muzzle", (.430, .011, .580), (.474, .0105, .573), .026, .0175, 1, .016), ("Jaw", (.420, 0, .562), (.466, 0, .557), .022, .013, 1, .016),
                   ("Bridge", (.435, 0, .604), (.477, 0, .589), .016, .010, 1, .018)], 1.20)
    EARS = dict(line=((.374, .050, .658), (.362, .072, .738)), r=(.034, .025, .0045), flat=.34, melt=.014)
    TAIL = dict(root=(-.350, .535), long=.17, r=(.024, .023, .024, .023, .018), down=62, curl=-6, melt=.006)
    FRONT = dict(blade=(.115, .555), joint=(.222, .430), mid=(.150, .300), low=(.180, .112), ball=(.196, .028), toe=(.042, -.006), wide=.066, side=.060,
                 r=(.044, .056, .040, .029, .025, .027, .034, .026), flat=(.55, .66, .84), melt=(.05, .018, .012), out=.10,
                 roll=.70, lift=.075, fold=1.05, swing=.9)
    HIND = dict(blade=(-.215, .545), joint=(-.245, .500), mid=(-.125, .345), low=(-.330, .195), ball=(-.278, .028), toe=(.042, -.006), wide=.062, side=.058,
                r=(.070, .082, .050, .030, .0235, .026, .033, .026), flat=(.68, .62, .74), melt=(.05, .018, .012), out=.08, seat=(.075, .05, .046),
                roll=.62, lift=.060, fold=.80, swing=.9)
    EYE, EYE_SIZE = (.459, .033, .607), .0088
    NOSE = (.5095, 0, .5875, .0115)
    IRIS = ((.004, .003, .002), (.26, .19, .07), (.17, .12, .04), (.004, .003, .002))
    UNDER, PALE_WOOL, SNOW = .60, np.array([.34, .31, .29]), .40
    HAIR = (("Pelvis", (.040, (-1, 0, -.45), 1)), ("Loin", (.040, (-1, 0, -.45), 1)), ("Chest", (.042, (-1, 0, -.5), 1)), ("Withers", (.042, (-1, 0, -.3), 1)),
            ("Breast", (.050, (-.5, 0, -1), 1)), ("Neck", (.050, (-1, 0, -.6), 1)), ("Nape", (.044, (-1, 0, -.5), 1.1)), ("Head", (.017, (-1, 0, .1), 1.8)),
            ("Cheek", (.072, (-.62, 0, -1), 2.2)), ("Brow", (.010, (-1, 0, .3), 2.2)), ("Muzzle", (.007, (-1, 0, -.1), 3)), ("Jaw", (.014, (-.8, 0, -.7), 2.6)),
            ("Bridge", (.006, (-1, 0, .1), 3)), ("EarB", (.018, "along", 2.6)), ("Ear", (.014, "along", 2.2)), ("Tail", (.032, "along", 2)),
            ("FL0", (.036, (-.6, 0, -1), 1)), ("FR0", (.036, (-.6, 0, -1), 1)), ("FL1", (.032, (-.5, 0, -1), 1)), ("FR1", (.032, (-.5, 0, -1), 1)),
            ("HL0", (.040, (-.8, 0, -1), 1)), ("HR0", (.040, (-.8, 0, -1), 1)), ("HL1", (.036, (-.6, 0, -1), 1)), ("HR1", (.036, (-.6, 0, -1), 1)),
            ("HLback", (.038, (-.6, 0, -1), 1)), ("HRback", (.038, (-.6, 0, -1), 1)), ("FL2", (.024, "along", 1.2)), ("FR2", (.024, "along", 1.2)),
            ("HL2", (.026, "along", 1.2)), ("HR2", (.026, "along", 1.2)), ("FL5", (.022, "along", 1.8)), ("FR5", (.022, "along", 1.8)),
            ("HL5", (.022, "along", 1.8)), ("HR5", (.022, "along", 1.8)), ("", (.020, "along", 1.4)))

    def lengths(self):
        """Longer on the belly and the cheeks, and the tufts of the ears."""
        a, b = np.array(self.EARS["line"][0]), np.array(self.EARS["line"][1])
        high = np.max([((self.q * (1, s, 1) - a) @ (b - a)) / ((b - a) @ (b - a)) for s in (1, -1)], 0)
        tuft = self.part("EarB") * step(.80, .96, high)
        return (1 + .3 * step(-.3, -.9, self.n[:, 2]) * self.part("Chest", "Loin", "Breast")) * (1 + 3.4 * tuft)

    def tint(self, q, w, n, own):
        """Pale greyish buff with faint spots, white below, black tufts, tail tip and lines of the face."""
        def part(*starts):
            return w[:, [m.startswith(starts) for m in self.names]].sum(1)

        f, l, u = q.T
        wave = waves(q, .09, 21) * .5 + waves(q, .03, 22) * .3 + .5 * own
        buff, dark, grey = np.array([.50, .335, .195]), np.array([.34, .225, .140]), np.array([.52, .44, .36])
        white, black = np.array([.76, .73, .69]), np.array([.022, .019, .018])
        c = np.tile(buff, (len(q), 1))

        def mix(amount, colour):
            nonlocal c
            c = c + (np.array(colour) - c) * np.clip(amount, 0, 1)[:, None]

        body = part("Pelvis", "Loin", "Chest", "Withers", "Breast", "Neck", "Nape")
        legs = part("FL", "FR", "HL", "HR")
        mix(.50 + .25 * wave, grey)
        mix(.5 * body * step(.55, .62, u + .02 * wave), dark)
        mix(.55 * body * step(.46, .40, u + .03 * wave), white)
        mix(body * step(-.35, -.75, n[:, 2] + .12 * wave), white)
        spots = cells(q * (1, 1.2, 1.15), .058, 3.1)
        inner = np.where(l > 0, n[:, 0] < -.3, n[:, 0] > .3)       # the inside of the legs is pale
        mix(.40 * legs * inner, white)
        mix(spots * (.95 * legs * step(.10, .16, u) + .75 * body * step(-.2, .2, n[:, 2] + .35)), np.array([.070, .040, .024]))
        mix(.40 * part("FL5", "FR5", "HL5", "HR5", "FL4", "FR4", "HL4", "HR4"), white)
        mix(part("Breast", "Neck", "Nape") * step(.05, -.5, n[:, 2] + .15 * wave), white)
        mix(part("Jaw"), white)
        mix(.85 * part("Muzzle") * step(.590, .576, u), white)
        mix(.75 * part("Cheek") * step(.592, .565, u + .004 * wave), white)
        cheek = part("Cheek", "Head", "Nape") * step(.026, .040, np.abs(l))
        for at in (.356, .398):                                    # dark lines in the ruff
            mix(.9 * cheek * np.exp(-((f + .5 * (u - .56) - at) / .0085) ** 2) * step(.605, .59, u) * step(.505, .525, u), black)
        mix(.6 * part("Head", "Brow") * step(.638, .652, u) * step(.3, .8, np.cos(l * 350)) * step(.040, .032, np.abs(l)), dark * .55)
        for s in (1, -1):
            d = np.linalg.norm(q - self.eye * (1, s, 1), axis=1)
            mix(.55 * step(self.EYE_SIZE * 2.9, self.EYE_SIZE * 2.0, d) * step(-.3, .5, np.abs(u - self.eye[2]) / self.EYE_SIZE - .8), white)
            slant = np.linalg.norm((q - self.eye * (1, s, 1)) * (.72, .72, 1.25), axis=1)
            mix(step(self.EYE_SIZE * 1.75, self.EYE_SIZE * 1.3, slant), black)
        nose = np.linalg.norm(q - self.NOSE[:3], axis=1)
        mix(step(self.NOSE[3] * 1.45, self.NOSE[3] * 1.05, nose), [.075, .030, .026])
        ears = part("EarA", "EarB")
        back = step(-.15, .15, n[:, 1])
        mix(ears * back, black)
        mix(.7 * ears * back * np.exp(-((u - .695) / .012) ** 2), grey)
        mix(ears * (1 - back) * .7, white * .8)
        mix(ears * step(.716, .724, u), black)
        along = np.linalg.norm(q - (self.TAIL["root"][0], 0, self.TAIL["root"][1]), axis=1) / self.TAIL["long"]
        mix(part("Tail") * step(.50, .62, along + .05 * wave), black)
        return c * (1 + .10 * wave)[:, None]


WALK = (.88, .64,(.27, .77, 0, .5), .62)    # stride, share on the ground, beginning of FL FR HL HR in the cycle, how far apart the feet are
# From behind the large tree on the left, down into the clearing, and out on the right in front of everything
LINE = curve([(-12.8, 16.4), (-10.3, 15.5), (-7.4, 14.6), (-4.4, 13.5), (-1.8, 12.4), (.6, 11.3), (3.0, 10.25), (5.4, 9.75), (7.8, 9.7), (10.5, 9.9)])
SEAT = .35                                   # x where it sits


def visit(animal, height):
    """The whole visit: bones and places of 900 frames, prints, bursts of snow, and a report."""
    w = Walk(animal, LINE, height, .040, 23, calm=True)
    start = w.at_x(-11.6)
    w.begin(start)
    a = w.go(.85, w.at_x(SEAT), 1.27, WALK, quick=0, slow=1.4, seed=3)         # comes and stops
    seat = a + .75                                                            # begins to sit down
    here_s = w.at_x(SEAT)
    fore, hind = animal.base(0)[0], animal.base(2)[0]
    BACK, NEAR = .10, .20                                                     # the front feet step back, the hind feet forward
    w.step(0, seat - .05, .30, here_s + fore - BACK * .6)
    w.step(2, seat + .02, .32, here_s + hind + NEAR * .9)
    w.step(3, seat + .36, .32, here_s + hind + NEAR)
    w.step(1, seat + .70, .30, here_s + fore - BACK)
    rise = seat + 6.6                                                         # gets up again
    for i, t in ((1, .30), (2, .70), (0, .80), (3, 1.05)):
        w.step(i, rise + t, .32, w.stand(i, here_s)[0])
    leave = rise + 1.45
    w.go(leave, w.at_x(9.7), 1.32, WALK, quick=1.0, slow=.5, seed=5)

    def act(t, v):
        s = float(np.interp(t, w.t, w.s))
        walk = float(smooth(v / 1.0))
        phase = 2 * math.pi * s / WALK[0]
        slow, small = drift(t, 5, 1.4), drift(t, 6, .4)
        sit = keys(t, (seat + .30, 0), (seat + 1.55, 1), (rise, 1), (rise + 1.15, 0))
        q = {}
        q["sit"] = math.radians(41) * sit
        q["arch"] = math.radians(20) * sit + math.radians(2) * walk * math.sin(2 * phase)
        q["shift"] = -.115 * sit
        q["z"] = walk * (.007 * math.sin(2 * phase + .5) - .032) - .035 * sit + .003 * sit * math.sin(6.283 * .45 * t)      # breathes
        q["pitch"] = walk * .010 * math.sin(2 * phase + 1.6)
        q["roll"] = walk * .022 * math.sin(phase + .3)
        q["bend"] = walk * .07 * math.sin(phase + 1.2)
        # Sits: looks ahead, slowly to the viewer, listens behind it, to the viewer again
        look = keys(t, (seat + 1.7, 0), (seat + 2.3, 1), (seat + 4.0, 1), (seat + 4.45, 0), (rise - 1.0, 0), (rise - .55, .8), (rise + .2, .8), (rise + .9, 0))
        far = keys(t, (seat + 4.05, 0), (seat + 4.6, 1), (rise - 1.05, 1), (rise - .6, 0))
        later = keys(t, (leave + 2.7, 0), (leave + 3.2, 1), (leave + 4.4, 1), (leave + 4.9, 0))                             # a glance while it walks
        q["neck"] = math.radians(-20 * walk + 3 * walk * math.sin(2 * phase + 2.2) + 2.5 * slow - 24 * sit + keys(t, (a, 0), (a + .5, 6), (seat + .5, 0)))
        q["head"] = math.radians(-6 - 4 * walk + 2.5 * slow + 1.5 * small + keys(t, (rise + .2, 0), (rise + .7, -10), (leave, 0)))
        q["neckyaw"] = -.46 * look + .34 * far - .25 * later + .04 * slow
        q["headyaw"] = -.66 * look + .46 * far - .55 * later + .06 * small
        q["headroll"] = math.radians(5 * look * slow + 3 * small * sit)
        flick = math.exp(-((t - seat - 3.1) / .06) ** 2) + math.exp(-((t - seat - 3.3) / .06) ** 2)
        turned = .9 * far
        q["ears"] = (.22 * walk + .9 * flick + turned * .5, .22 * walk + turned + .25 * small * sit)
        q["tail"] = 62 + 6 * slow - 12 * walk - 132 * sit                     # lies on the snow behind it, and twitches
        q["curl"] = -6 + sit * (6 - 5 * (.5 + .5 * math.sin(6.283 * .7 * t)))
        q["sway"] = .10 * walk * math.sin(phase) + .35 * sit * math.sin(6.283 * .55 * t)
        flat = {}                                                             # sitting: the whole hind foot lies on the snow
        for i in (2, 3):
            flat[i] = (-1.02 * sit, 0)
        q["lean"] = flat
        return q

    bones, places = w.frames(act)
    prints = [p for p in w.prints(*PRINT)]
    x, y, d = w.place(here_s - .30)
    prints.append((x, y, d, .34, .26, .035, seat + 1.2))                      # where it sat
    report = f"stops {a:.1f}, sits {seat + 1.2:.1f}-{rise:.1f}, leaves {leave:.1f}"
    return w, bones, places, np.array(prints), np.zeros((0, 6)), report


ANIMAL = Lynx
