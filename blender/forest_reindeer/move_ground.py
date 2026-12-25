"""The surface of the snow, the same for the planning of the feet (move.py) and for the pictures."""
import numpy as np

import path as way

big = way.forest["relief"]("snow_02/textures/snow_02_disp_4k.png", 2.3, .075)
fine = way.forest["relief"]("snow_010a/Snow010A_2K-JPG_Displacement.jpg", .9, .028)


def height(x, y):
    return way.ground(x, y) + (.5 * big(x, y) + .5 * fine(x, y)) * way.forest["step"](24, 13, np.asarray(y, float))
