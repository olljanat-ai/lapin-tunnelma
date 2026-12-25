# Lynx log

A Eurasian lynx in winter fur that visits the snowfall scene: `snowfall_lynx.mp4`, made in `blender/forest_lynx`. The user asked for it with the fox
(`docs/FOX_LOG.md`) on 2026-12-25 and accepted all stages and both releases in advance. **Not seen on a TV yet**, and the user has not watched the video
before the release.

- No downloaded model: `lynx.py` has only the shape, colours and choreography. Everything else is the fox's `critter.py` and scripts, with `--animal lynx`.
- It is in the same draw as the hare, the fox and the reindeer.

## The visit

Comes from behind the large tree on the left, walks down to the clearing, stops at 11.7 s and sits down at 13.6 s. Looks at the viewer, listens
behind it, looks at the viewer again, rises at 19.0 s, leaves at 20.5 s with one more glance, and goes out on the right. Seen in frames 35-822, 9.6-16 m away.

## How to make it again

As the fox, `docs/FOX_LOG.md`, with `--animal lynx --folder visit_01`. The encoding settings must be exactly the same.

| Check | Result |
|---|---|
| Frames 1-30 and 871-900 against the snowfall, before encoding | all 60 identical |
| Missing frames, gaps in the layers | none (793 layers, 31-823) |
| Jumps in size and light | only when almost all of it is hidden, at the beginning and the end |
| Decoder header against `snowfall.mp4` | the same |
| Feet | slide 0 mm (middle value), 39 mm at most |
| Size | 28.0 MB, all eight videos about 196 MB |

Weak: the coat is rather dark and grey in the blue light, and the tracks are faint.

## Learned

- `look_01`: the head was too small, the eyes round like an owl's and the spots hidden by the fur. Head 20 % larger, slanted dark eye corners, smaller hair tufts.
- The first walk left legs up to 32 cm short. `Walk(calm=True)`, a shorter stride and a lower body brought it to 7 cm.
- The tail went through the snow when it sat. It now lies on the snow behind it.
- Nearest stalk to the middle line of the body is 0.34 m, half a body is about 0.15 m.
