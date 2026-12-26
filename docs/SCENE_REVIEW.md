# TV scene review, 2026-12-26

## What the app plays

At `e3d8705`, the app pins [media-v8](https://github.com/olljanat-ai/lapin-tunnelma/releases/tag/media-v8).
I checked the six Tuli and Lumisade downloads against `media.sha256`. All six also match
the release digests in [media-v9](https://github.com/olljanat-ai/lapin-tunnelma/releases/tag/media-v9).
The extra lynx clip in v9 crosses the same clearing and pauses near the centre. It is
[on hold](FOX_LOG.md) and absent from both `media.sha256` and `Scene.ALL`.

[Media-v10](https://github.com/olljanat-ai/lapin-tunnelma/releases/tag/media-v10)
retains all six digests and replaces only `aurora_lake.mp4` relative to v8. The
release tag points at `e3d8705`, so checking out the tag alone still fetches v8.
Check `media.version` when comparing an installed APK with the new release.

`MainActivity` passes the selected scene's resource and visitor list to `VideoLoop`.
Both scenes have a single selectable video. Left/right starts a new scene at zero.
Up/down cannot select an animal. Recreating the surface also restarts the base clip.
The player keeps one decoder running across file boundaries and offsets timestamps
using the smallest and largest presentation times, allowing for reordered frames.

## Tuli

`fire_far.mp4` has had the same digest since media-v6. The camera stays fixed on a fire
low in the frame, with tracks behind it and stacked wood at right. At about 6.7 s
the flame rises well above the logs. By 13.3 s the flame is lower and wider. The
snow remains softly lit. In `blender/campfire/scene.py`, `calm_light` smooths lamp
intensity across the loop boundary and spark lifetimes scale with flame speed.

The boundary change is larger than a typical frame but smaller than **all 15 internal
keyframe changes** (1.979–2.285). Even the top third, away from the fire, changes by
1.691 at the seam versus 1.786–1.939 at those keyframes. This is consistent with
periodic changes in encoded texture. Check the dark tree line around 1.97 and 3.57 s
as well as at 30 s before changing the fire simulation.

## Lumisade

`snowfall_real.c` draws flakes over the Blender forest. `snowfall_hare.c` reuses that
code for visits and composites the animal, its shadow and tracks with depth-aware snow.
The resulting clips share the same camera and clearing. Sample times within each visit:

| Clip | What to look for |
|---|---|
| Hare | Bounding from the left at 6.7 s, sitting near centre at 10 s. Low contrast against the snow. |
| Reindeer | Adult and calf moving right at 10 s, feeding around 13.3 s and nearing the right trees at 23.3 s. |
| Fox | Moving in from the left at 3.3 s, nose down in the snow at 10 s, leaving to the right by 23.3 s. |
| Bear | Enters from the right, pauses near centre around 13–17 s and reaches the left trees around 23 s. |

The release build draws a visitor at a loop boundary after a random 180–270 s wait,
then 480–690 s between draws. Selection happens while feeding the decoder, slightly
ahead of display. The player always returns to ordinary snowfall after a visit.
The bear has a 30-minute cooldown in process memory. Switching scenes retains it,
restarting the process clears it. Debug waits are 15–20 s and 45–50 s, with a
two-minute bear cooldown.

## Encoded transitions

All six files decoded to 900 frames each. Each is a silent 1920×1080 AVC High 4.1
loop, 30 fps for 30 s, limited-range BT.709, with a keyframe at zero. The five
snowfall files each have one keyframe and identical AVC configuration bytes.
The player can switch among them without changing codec setup.

Measurements from [check-loops.py](MEDIA.md#check-the-encoded-loops) are mean absolute
differences between decoded luma planes, in 8-bit levels. The last two columns measure
the actual transitions from and to plain snowfall. Visitors never loop into themselves.

| Clip | Median step | Largest internal step | Self-loop | Into visit | Out of visit |
|---|---:|---:|---:|---:|---:|
| Fire | 0.8212 | 2.2848 | 1.8407 | | |
| Snow | 1.7024 | 2.0341 | 2.5997 | | |
| Hare | 1.7078 | 2.0544 | | 2.6410 | 2.6398 |
| Reindeer | 1.7309 | 2.0577 | | 2.5997 | 2.6080 |
| Fox | 1.7145 | 2.0701 | | 2.6418 | 2.6494 |
| Bear | 1.7205 | 2.0570 | | 2.6436 | 2.6458 |

For comparison, the [media-v7](https://github.com/olljanat-ai/lapin-tunnelma/releases/tag/media-v7)
base snowfall (12 Mbit/s, digest checked against `2cf602a`) measures 1.7369 median,
1.8660 maximum and 2.4509 at the seam. The older encode reduces the seam difference
by about 6% and still has a larger step there than anywhere inside the clip.

**First TV check:** watch fine detail in the distant forest as plain snowfall wraps,
then repeat at visitor entry and exit. The ordinary seam is 53% above the median step.
Adding a visitor changes that seam score by at most 0.050. If a pulse is visible,
compare the 7.7 Mbit/s encode with the higher-rate media-v7 base loop on the same
display before adjusting animal motion. These measurements cannot establish a visible
hitch or measure hardware decoder timing. Visual observations used sampled frames.

## Revontulet after media-v10 publication

The new `aurora_lake.mp4` matches the published SHA-256 digest beginning
`17a4876204bb`. All 900 frames decoded. It has the same 30-second silent HD
format as the other scenes. The app opens it as a single looping file without
visitors. The encoded loop step is 0.8203, inside the range of its 14 other
keyframe changes (0.6820–0.8651). The median step is only 0.0733. On a TV,
watch the dark sky for periodic changes in fine detail during the quiet stretch
around 20–27 s as well as at the wrap.

In `blender/aurora_lake/combine.py`, the snow lighting mixes 34% of the aurora
colour with a cool white. The renderer softens weaker folds and draws stars
of varied brightness. At 6.7–10 s the bright green curtain spreads across the
centre and lights the ice below it. Around 17–20 s the brightest rays shift
left behind the trees. The cabin windows remain a distinct warm point.

The colour change is measurable against the v8 file. At 10 s the mean decoded
RGB of the lower-left snow changes from **(50, 85, 73) to (60, 87, 93)**,
while the ice reflection changes from **(38, 74, 62) to (50, 98, 83)**.
The snow loses its green cast while the reflection stays green. The same
green/blue ordering holds at 0 and 20 s. To reproduce, decode to RGB24 with
FFmpeg and average the rectangles (x, y, width, height) (50, 900, 300, 150)
and (760, 815, 340, 105) at 1920×1080.

## Playback risks found in code

* `VideoLoop.startNext` sets `rareUsed` on entry but leaves it set after returning to
  ordinary snow. A later exception in normal playback can therefore remove a healthy
  visitor for the rest of that player's lifetime and restart playback. To reproduce,
  inject a normal read failure several loops after a successful visit. A fix should
  account for queued visitor frames until output reaches the normal clip again.
* `VideoLoop.stop` joins for up to two seconds on the UI thread. If a codec stalls
  longer, the next player can start while the old one still owns the surface. Test
  rapid left/right changes and Home/return on the slowest supported TV, watching for
  stalled input, overlapping decoder sessions and surface errors.

These are inspection findings. Neither failure was reproduced on a TV.
