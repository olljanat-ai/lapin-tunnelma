"""Reads the model that tools/render/reindeer.c writes, and moves it to a pose. Only numpy, no Blender."""
import numpy as np


class Data:
    def __init__(self, path):
        raw = open(path, "rb").read()
        head = np.frombuffer(raw, "<i4", 9)
        if head[0] != 0x31524452:
            raise SystemExit(f"ERROR: {path} is not a reindeer model")
        nv, nq, self.skin_faces, nh, self.points, nb, self.frames, ne = (int(n) for n in head[1:])
        at = 36

        def take(kind, *shape):
            nonlocal at
            n = int(np.prod(shape))
            a = np.frombuffer(raw, kind, n, at).reshape(shape)
            at += n * 4
            return a

        f, i, k = "<f4", "<i4", self.points
        self.p, self.colour, self.bone, self.weight = take(f, nv, 3), take(f, nv, 3), take(i, nv, 4), take(f, nv, 4)
        self.faces = take(i, nq, 4)
        self.hair, self.hair_colour, self.hair_radius = take(f, nh, k, 3), take(f, nh, k, 3), take(f, nh)
        self.hair_bone, self.hair_weight = take(i, nh, 4), take(f, nh, 4)
        self.eyes = take(f, ne, 5)                       # x, y, z, radius, bone
        self.poses = take(f, self.frames, nb, 3, 4)
        assert at == len(raw), "the file is cut short"

    @staticmethod
    def move(bones, bone, weight, q):
        m = (bones[bone] * weight[:, :, None, None]).sum(1)
        return np.einsum("nij,n...j->n...i", m[:, :, :3], q) + (m[:, :, 3] if q.ndim == 2 else m[:, None, :, 3])

    def pose(self, frame, place=None):
        """Points of the skin, points of the hairs and the centres of the eyes. 'place' is a 4 x 4 matrix."""
        b = self.poses[frame]
        if place is not None:
            place = np.array(place, np.float32)
            b = np.einsum("ij,njk->nik", place[:3, :3], b)
            b[:, :, 3] += place[:3, 3]
        eyes = np.array([b[int(e[4]), :, :3] @ e[:3] + b[int(e[4]), :, 3] for e in self.eyes])
        return self.move(b, self.bone, self.weight, self.p), self.move(b, self.hair_bone, self.hair_weight, self.hair), eyes
