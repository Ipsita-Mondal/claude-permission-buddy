"""Builds "Mishmish", an original skinny, nervous lavender cat, as a GLB.

    blender --background --factory-startup --python blender/silent_cat.py -- \
        --out web/models/silent_cat.glb [--preview preview_dir]

Mishmish is an original design: lavender fur with purple stripes, huge worried eyes
with tiny pupils, big ears, a pink bean nose and a long thin tail. Part names and
sizes: see cartoon_parts.py.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cartoon_parts import Part, finish, start  # noqa: E402

args = start({
    "Fur": (0.74, 0.64, 0.90),
    "Stripe": (0.47, 0.35, 0.66),
    "Cream": (0.98, 0.93, 0.86),
    "EarInner": (0.98, 0.68, 0.76),
    "Nose": (0.96, 0.48, 0.62),
    "Whisker": (0.25, 0.20, 0.30),
    "EyeWhite": (1.0, 1.0, 1.0),
    "Pupil": (0.06, 0.05, 0.05),
    "MouthDark": (0.40, 0.08, 0.14),
})

# ---------- body ----------
body = Part("Body", (0, 0, 0))
body.ellipsoid((0, 0.45, 0), (0.46, 0.42, 0.42), "Fur")                     # head
for side in (-1, 1):
    body.cylinder((0.27 * side, 0.88, -0.02), 0.40, 0.15, "Fur", radius_top=0,
                  rotation=(0, 0, -14 * side))                              # big ears
    body.cylinder((0.27 * side, 0.86, 0.05), 0.30, 0.09, "EarInner", radius_top=0,
                  rotation=(0, 0, -14 * side))
    # worried brows: inner ends raised
    body.ellipsoid((0.16 * side, 0.72, 0.33), (0.08, 0.022, 0.03), "Stripe",
                   rotation=(0, 0, -18 * side))
    for tilt in (-8, 8):                                                    # whiskers
        body.cylinder((0.30 * side, 0.30 + tilt * 0.004, 0.33), 0.28, 0.007, "Whisker",
                      rotation=(0, 0, 90 + tilt * side), segments=8)
# purple stripes across the top of the head
body.ellipsoid((0, 0.845, 0.06), (0.045, 0.022, 0.14), "Stripe", rotation=(-25, 0, 0))
for side in (-1, 1):
    body.ellipsoid((0.13 * side, 0.835, 0.07), (0.04, 0.02, 0.12), "Stripe",
                   rotation=(-25, 0, 14 * side))
body.ellipsoid((0, 0.30, 0.33), (0.17, 0.11, 0.09), "Cream")                # muzzle
body.ellipsoid((0, 0.37, 0.42), (0.055, 0.035, 0.03), "Nose")               # bean nose
body.ellipsoid((0, -0.30, 0), (0.30, 0.38, 0.28), "Fur")                    # skinny torso
body.ellipsoid((0, -0.32, 0.19), (0.19, 0.28, 0.1), "Cream")                # belly
for height in (-0.12, -0.30, -0.48):                                        # back stripes
    body.ellipsoid((0, height, -0.25), (0.2, 0.035, 0.05), "Stripe")
# long thin tail with a striped tip
for step in range(14):
    t = step / 13
    colour = "Stripe" if step >= 11 else "Fur"
    body.ellipsoid((0.08 + 0.45 * t, -0.58 + 0.75 * math.sin(t * 1.5), -0.26 - 0.05 * t),
                   (0.04, 0.04, 0.04), colour, segments=16)
body.build()

# ---------- eyes: huge and nervous, tiny pupils ----------
for name, side in (("Eye_L", -1), ("Eye_R", 1)):
    eye = Part(name, (0.16 * side, 0.51, 0.36))
    eye.ellipsoid((0, 0, 0), (0.12, 0.15, 0.06), "EyeWhite")
    eye.ellipsoid((0, -0.02, 0.05), (0.03, 0.035, 0.02), "Pupil")
    eye.build()

# ---------- mouth: small, anxious ----------
mouth = Part("Mouth", (0, 0.22, 0.40))
mouth.ellipsoid((0, 0, 0), (0.08, 0.03, 0.04), "MouthDark")
mouth.build()

# ---------- arms (origin = shoulder) ----------
for name, side in (("Arm_L", -1), ("Arm_R", 1)):
    arm = Part(name, (0.31 * side, -0.12, 0))
    arm.ellipsoid((0, 0, 0), (0.07, 0.07, 0.07), "Fur")                     # shoulder
    arm.tube((0, -0.02, 0), 0.32, 0.055, "Fur")
    arm.ellipsoid((0, -0.40, 0), (0.07, 0.075, 0.07), "Cream")              # paw
    arm.build()

# ---------- legs (origin = hip) ----------
for name, side in (("Leg_L", -1), ("Leg_R", 1)):
    leg = Part(name, (0.13 * side, -0.62, 0))
    leg.ellipsoid((0, 0, 0), (0.08, 0.07, 0.08), "Fur")                     # hip
    leg.tube((0, 0, 0), 0.28, 0.06, "Fur")
    leg.ellipsoid((0, -0.34, 0.05), (0.09, 0.06, 0.15), "Cream")            # feet
    leg.build()

finish(args)
