"""Builds "Chotu", the buddy's original naughty-kid character, and exports it as a GLB.

    blender --background --factory-startup --python blender/naughty_kid.py -- \
        --out web/models/naughty_kid.glb [--preview preview_dir]

Chotu is an original design (backwards cap, lime T-shirt, denim shorts, sneakers);
he is not modelled on any existing cartoon character. Part names and sizes: see
cartoon_parts.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cartoon_parts import Part, finish, start  # noqa: E402

args = start({
    "Skin": (0.95, 0.76, 0.61),
    "Cheek": (0.97, 0.55, 0.55),
    "Hair": (0.16, 0.10, 0.07),
    "Brow": (0.10, 0.07, 0.05),
    "Cap": (0.92, 0.22, 0.20),
    "CapBrim": (0.98, 0.84, 0.20),
    "Shirt": (0.50, 0.85, 0.34),
    "ShirtLogo": (1.00, 0.62, 0.12),
    "Shorts": (0.23, 0.43, 0.82),
    "EyeWhite": (1.0, 1.0, 1.0),
    "Pupil": (0.06, 0.05, 0.05),
    "MouthDark": (0.45, 0.08, 0.12),
    "Tongue": (0.95, 0.45, 0.50),
    "Sock": (1.0, 1.0, 1.0),
    "Shoe": (0.95, 0.30, 0.10),
    "Sole": (1.0, 1.0, 1.0),
})

# ---------- body: head, face details, cap, torso, shorts ----------
body = Part("Body", (0, 0, 0))
body.ellipsoid((0, 0.42, 0), (0.50, 0.46, 0.46), "Skin")                   # big round head
for side in (-1, 1):
    body.ellipsoid((0.49 * side, 0.40, -0.02), (0.09, 0.12, 0.07), "Skin")  # ears
    body.ellipsoid((0.29 * side, 0.27, 0.34), (0.09, 0.065, 0.04), "Cheek")  # rosy cheeks
body.ellipsoid((0, 0.36, 0.45), (0.05, 0.04, 0.04), "Skin")                  # button nose
# thick eyebrows, one cocked up and one pulled down: the "I'm up to something" look
body.ellipsoid((-0.18, 0.62, 0.38), (0.11, 0.035, 0.04), "Brow", rotation=(0, 0, -14))
body.ellipsoid((0.18, 0.68, 0.35), (0.11, 0.035, 0.04), "Brow", rotation=(0, 0, 10))
# hair peeking out under the cap at the sides and back
for side in (-1, 1):
    body.ellipsoid((0.40 * side, 0.62, -0.08), (0.12, 0.14, 0.2), "Hair")
body.ellipsoid((0, 0.60, -0.30), (0.30, 0.18, 0.16), "Hair")
# backwards baseball cap: dome, button, brim sticking out at the back
body.ellipsoid((0, 0.66, -0.06), (0.47, 0.30, 0.44), "Cap")
body.ellipsoid((0, 0.96, -0.06), (0.04, 0.03, 0.04), "CapBrim")
body.ellipsoid((0, 0.62, -0.50), (0.28, 0.035, 0.18), "CapBrim", rotation=(-18, 0, 0))
# torso, T-shirt logo, shorts
body.ellipsoid((0, -0.28, 0), (0.36, 0.36, 0.32), "Shirt")
body.ellipsoid((0, -0.22, 0.29), (0.1, 0.1, 0.04), "ShirtLogo")
body.ellipsoid((0, -0.52, 0), (0.34, 0.2, 0.30), "Shorts")
body.build()

# ---------- eyes (origin = eye centre, so blinking squashes them in place) ----------
for name, side in (("Eye_L", -1), ("Eye_R", 1)):
    eye = Part(name, (0.17 * side, 0.47, 0.40))
    eye.ellipsoid((0, 0, 0), (0.095, 0.115, 0.06), "EyeWhite")
    eye.ellipsoid((0.02, -0.01, 0.045), (0.055, 0.065, 0.03), "Pupil")        # sly side-glance
    eye.ellipsoid((0.04, 0.02, 0.07), (0.016, 0.016, 0.01), "EyeWhite")       # sparkle
    eye.build()

# ---------- mouth (origin = mouth centre, the talking animation scales it on y) ----------
mouth = Part("Mouth", (0.02, 0.22, 0.40))
mouth.ellipsoid((0, 0, 0), (0.19, 0.045, 0.05), "MouthDark", rotation=(0, 0, 10))  # wide lopsided grin
mouth.ellipsoid((0.05, -0.012, 0.025), (0.07, 0.02, 0.04), "Tongue", rotation=(0, 0, 10))
mouth.build()

# ---------- arms (origin = shoulder) ----------
for name, side in (("Arm_L", -1), ("Arm_R", 1)):
    arm = Part(name, (0.36 * side, -0.10, 0))
    arm.ellipsoid((0, -0.02, 0), (0.13, 0.12, 0.12), "Shirt")                  # sleeve
    arm.tube((0, -0.06, 0), 0.30, 0.07, "Skin")
    arm.ellipsoid((0, -0.40, 0), (0.095, 0.1, 0.09), "Skin")                   # hand
    arm.build()

# ---------- legs (origin = hip) ----------
for name, side in (("Leg_L", -1), ("Leg_R", 1)):
    leg = Part(name, (0.15 * side, -0.62, 0))
    leg.tube((0, 0, 0), 0.26, 0.08, "Skin")
    leg.tube((0, -0.22, 0), 0.08, 0.085, "Sock")
    leg.ellipsoid((0, -0.36, 0.05), (0.12, 0.075, 0.17), "Shoe")
    leg.ellipsoid((0, -0.41, 0.05), (0.125, 0.03, 0.175), "Sole")
    leg.build()

finish(args)
