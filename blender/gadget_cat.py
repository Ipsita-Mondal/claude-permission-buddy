"""Builds "Tinku", an original mint-green robot cat with a tool belt, as a GLB.

    blender --background --factory-startup --python blender/gadget_cat.py -- \
        --out web/models/gadget_cat.glb [--preview preview_dir]

Tinku is an original design: pointy cat ears, a slate control panel with buttons,
an orange tool belt and boots, and a tail that ends in a light bulb. Part names and
sizes: see cartoon_parts.py.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cartoon_parts import Part, finish, start  # noqa: E402

args = start({
    "Fur": (0.45, 0.82, 0.70),
    "Cream": (0.98, 0.94, 0.84),
    "EarInner": (0.98, 0.66, 0.72),
    "Nose": (0.95, 0.45, 0.55),
    "Whisker": (0.15, 0.20, 0.20),
    "Belt": (0.98, 0.55, 0.15),
    "Buckle": (0.99, 0.85, 0.25),
    "ButtonRed": (0.93, 0.25, 0.25),
    "Panel": (0.24, 0.33, 0.40),
    "Dial": (0.55, 0.85, 0.95),
    "Bulb": (1.00, 0.92, 0.40),
    "EyeWhite": (1.0, 1.0, 1.0),
    "Iris": (0.20, 0.62, 0.45),
    "Pupil": (0.06, 0.05, 0.05),
    "MouthDark": (0.45, 0.08, 0.12),
    "Tongue": (0.95, 0.45, 0.50),
})

# ---------- body: head, ears, muzzle, whiskers, torso, belly panel, belt, tail ----------
body = Part("Body", (0, 0, 0))
body.ellipsoid((0, 0.42, 0), (0.52, 0.46, 0.46), "Fur")                     # round head
for side in (-1, 1):
    body.cylinder((0.30 * side, 0.84, -0.02), 0.32, 0.15, "Fur", radius_top=0,
                  rotation=(0, 0, -24 * side))                              # pointy ears
    body.cylinder((0.30 * side, 0.82, 0.05), 0.22, 0.09, "EarInner", radius_top=0,
                  rotation=(0, 0, -24 * side))
    for tilt in (-7, 7):                                                    # whiskers
        body.cylinder((0.36 * side, 0.26 + tilt * 0.004, 0.36), 0.30, 0.008, "Whisker",
                      rotation=(0, 0, 90 + tilt * side), segments=8)
body.ellipsoid((0, 0.26, 0.37), (0.21, 0.12, 0.1), "Cream")                 # muzzle
body.ellipsoid((0, 0.35, 0.47), (0.05, 0.035, 0.03), "Nose")
body.ellipsoid((0, -0.30, 0), (0.40, 0.38, 0.34), "Fur")                    # torso
body.ellipsoid((0, -0.27, 0.27), (0.2, 0.15, 0.08), "Panel")                # control panel
body.ellipsoid((-0.09, -0.24, 0.345), (0.035, 0.035, 0.02), "ButtonRed")
body.ellipsoid((0, -0.24, 0.35), (0.035, 0.035, 0.02), "Buckle")
body.ellipsoid((0.09, -0.24, 0.345), (0.035, 0.035, 0.02), "Dial")
body.ellipsoid((0, -0.32, 0.345), (0.11, 0.022, 0.02), "Dial")             # little screen
body.ellipsoid((0, -0.52, 0), (0.39, 0.06, 0.335), "Belt")                  # tool belt
body.ellipsoid((0, -0.52, 0.33), (0.07, 0.05, 0.03), "Buckle")
# tail: curls up behind him and ends in a light bulb
for step in range(9):
    t = step / 8
    body.ellipsoid((0.12 + 0.36 * t, -0.48 + 0.62 * math.sin(t * 1.4), -0.32 - 0.06 * t),
                   (0.05, 0.05, 0.05), "Fur", segments=16)
body.ellipsoid((0.50, 0.18, -0.38), (0.09, 0.11, 0.09), "Bulb")
body.build()

# ---------- eyes ----------
for name, side in (("Eye_L", -1), ("Eye_R", 1)):
    eye = Part(name, (0.17 * side, 0.50, 0.38))
    eye.ellipsoid((0, 0, 0), (0.11, 0.13, 0.06), "EyeWhite")
    eye.ellipsoid((0, -0.01, 0.045), (0.07, 0.08, 0.03), "Iris")
    eye.ellipsoid((0, -0.01, 0.065), (0.035, 0.045, 0.02), "Pupil")
    eye.ellipsoid((0.03, 0.03, 0.08), (0.018, 0.018, 0.01), "EyeWhite")     # sparkle
    eye.build()

# ---------- mouth: a warm, kind smile ----------
mouth = Part("Mouth", (0, 0.20, 0.45))
mouth.ellipsoid((0, 0, 0), (0.09, 0.035, 0.04), "MouthDark")
mouth.ellipsoid((0, -0.01, 0.02), (0.045, 0.018, 0.03), "Tongue")
mouth.build()

# ---------- arms (origin = shoulder) ----------
for name, side in (("Arm_L", -1), ("Arm_R", 1)):
    arm = Part(name, (0.40 * side, -0.15, 0))
    arm.ellipsoid((0, 0, 0), (0.1, 0.1, 0.1), "Fur")                        # shoulder
    arm.tube((0, -0.02, 0), 0.28, 0.08, "Fur")
    arm.ellipsoid((0, -0.36, 0), (0.1, 0.1, 0.1), "Fur")                    # paw
    arm.ellipsoid((0, -0.40, 0.05), (0.06, 0.05, 0.05), "Cream")            # paw pad
    arm.build()

# ---------- legs (origin = hip) ----------
for name, side in (("Leg_L", -1), ("Leg_R", 1)):
    leg = Part(name, (0.17 * side, -0.66, 0))
    leg.ellipsoid((0, 0, 0), (0.11, 0.1, 0.11), "Fur")                      # hip
    leg.tube((0, 0, 0), 0.22, 0.09, "Fur")
    leg.ellipsoid((0, -0.30, 0.05), (0.13, 0.08, 0.17), "Belt")             # orange boots
    leg.build()

finish(args)
