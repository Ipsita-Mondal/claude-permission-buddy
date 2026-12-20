#!/usr/bin/env python3
"""Turns a short video of a character on a white background (a screen recording of a GIF,
say) into a looping sprite sheet the buddy can play.

usage: make_animation.py VIDEO CHARACTER ACTION [--facing left|right|front] [--height 300]
    CHARACTER  naughty_kid | gadget_cat | silent_cat
    ACTION     run  (played while running)  or  ask  (popping up, waving, standing by the card)

Needs ffmpeg and numpy (the Kokoro venv has it:
    ~/.claude/permission-buddy/kokoro-venv/bin/python tools/make_animation.py ...).
Writes ~/.claude/permission-buddy/web/anim/<character>_<action>.png and updates
web/animations.js there. Both stay on your Mac: they're your own art, not part of the repo.
The white background is made transparent by the buddy when it loads the sheet.
"""
import argparse
import base64
import json
import math
import os
import shutil
import subprocess
import sys

import numpy

SUPPORT_WEB = os.path.expanduser("~/.claude/permission-buddy/web")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"


def read_frames(video, work_height=600):
    """All frames, scaled to work_height, as one uint8 array (n, h, w, 3), plus the fps."""
    probe = json.loads(subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,avg_frame_rate", "-of", "json", video],
        capture_output=True, text=True, check=True).stdout)["streams"][0]
    numerator, denominator = probe["avg_frame_rate"].split("/")
    fps = float(numerator) / float(denominator or 1)
    height = min(work_height, probe["height"]) // 2 * 2
    width = round(probe["width"] * height / probe["height"]) // 2 * 2
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", video, "-vf", f"scale={width}:{height}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frames = numpy.frombuffer(raw, numpy.uint8).reshape(-1, height, width, 3)
    return frames, fps


def character_mask(frames):
    """Pixels that belong to the drawing: coloured or dark (not white, not faint UI lines)."""
    as_int = frames.astype(numpy.int16)
    saturation = as_int.max(axis=-1) - as_int.min(axis=-1)
    darkness = 255 - as_int.mean(axis=-1)
    return (saturation > 45) | (darkness > 120)


def character_box(frames):
    """Crop box (top, bottom, left, right) around the drawing in every frame. It starts from the
    coloured pixels, so a mouse pointer or a grey window edge in a screen recording is ignored
    unless it touches the character."""
    as_int = frames.astype(numpy.int16)
    coloured = ((as_int.max(axis=-1) - as_int.min(axis=-1)) > 45).any(axis=0)
    rows, columns = numpy.where(coloured.any(axis=1))[0], numpy.where(coloured.any(axis=0))[0]
    if not len(rows):
        sys.exit("couldn't find a character in the video")
    height, width = frames.shape[1:3]
    grow_y, grow_x = int(0.12 * (rows[-1] - rows[0])), int(0.12 * (columns[-1] - columns[0]))
    top, bottom = max(rows[0] - grow_y, 0), min(rows[-1] + grow_y + 1, height)
    left, right = max(columns[0] - grow_x, 0), min(columns[-1] + grow_x + 1, width)
    # within that neighbourhood, include outlines and black hair too
    near = character_mask(frames[:, top:bottom, left:right]).any(axis=0)
    rows, columns = numpy.where(near.any(axis=1))[0], numpy.where(near.any(axis=0))[0]
    return top + rows[0], top + rows[-1] + 1, left + columns[0], left + columns[-1] + 1


def unique_poses(frames, times):
    """Drops frames that repeat the previous pose (a GIF shown at 60 fps repeats each pose)."""
    small = frames[:, ::4, ::4].astype(numpy.float32)
    keep = [0]
    for index in range(1, len(frames)):
        if numpy.abs(small[index] - small[keep[-1]]).mean() > 1.0:   # compression noise stays under ~0.6
            keep.append(index)
    return frames[keep], times[keep]


def find_loop(poses):
    """Shortest run of poses after which the drawing comes back to the first pose."""
    small = poses[:, ::4, ::4].astype(numpy.float32)
    differences = [numpy.abs(small[k] - small[0]).mean() for k in range(len(poses))]
    typical = numpy.median(differences[1:]) if len(differences) > 2 else 1
    for k in range(3, len(poses)):
        if differences[k] < typical * 0.2:
            return k
    return len(poses)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("character", choices=["naughty_kid", "gadget_cat", "silent_cat"])
    parser.add_argument("action", choices=["run", "ask"])
    parser.add_argument("--facing", choices=["left", "right", "front"], default="front",
                        help="which way the drawing faces (run clips are flipped to match the direction)")
    parser.add_argument("--height", type=int, default=300, help="frame height in the sheet, pixels")
    parser.add_argument("--max-frames", type=int, default=48)
    args = parser.parse_args()

    frames, fps = read_frames(args.video)
    top, bottom, left, right = character_box(frames)
    frames = frames[:, top:bottom, left:right]
    times = numpy.arange(len(frames)) / fps
    poses, pose_times = unique_poses(frames, times)
    loop_length = find_loop(poses)
    poses, pose_times = poses[:loop_length], pose_times[:loop_length + 1]
    if loop_length < len(pose_times):
        loop_seconds = pose_times[loop_length] - pose_times[0]
    else:
        loop_seconds = (len(frames) - 1) / fps
    if len(poses) > args.max_frames:          # keep the sheet small: evenly thin the poses
        poses = poses[numpy.linspace(0, len(poses) - 1, args.max_frames).round().astype(int)]
    play_fps = len(poses) / max(loop_seconds, 0.1)

    # one crop box around the character in every pose, with a little room
    # a little white room around the character in each tile
    pad = int(0.04 * poses.shape[1])
    tiles = numpy.pad(poses, ((0, 0), (pad, pad), (pad, pad), (0, 0)), constant_values=255)
    # outside the crop's own background, make near-white pure white so the buddy's
    # flood fill treats it as background
    tiles = numpy.where((tiles.min(axis=-1, keepdims=True) > 228), 255, tiles).astype(numpy.uint8)

    count, tile_height, tile_width = tiles.shape[:3]
    columns = math.ceil(math.sqrt(count * tile_height / tile_width))
    rows = math.ceil(count / columns)
    sheet = numpy.full((rows * tile_height, columns * tile_width, 3), 255, numpy.uint8)
    for index, tile in enumerate(tiles):
        row, column = divmod(index, columns)
        sheet[row * tile_height:(row + 1) * tile_height, column * tile_width:(column + 1) * tile_width] = tile

    anim_directory = os.path.join(SUPPORT_WEB, "anim")
    os.makedirs(anim_directory, exist_ok=True)
    sheet_name = f"{args.character}_{args.action}.png"
    scale = args.height / tile_height
    out_width = round(sheet.shape[1] * scale) // 2 * 2
    out_height = rows * args.height
    subprocess.run(
        [FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{sheet.shape[1]}x{sheet.shape[0]}", "-i", "-",
         "-vf", f"scale={out_width}:{out_height}:flags=lanczos", os.path.join(anim_directory, sheet_name)],
        input=sheet.tobytes(), check=True)

    index_path = os.path.join(anim_directory, "index.json")
    try:
        with open(index_path) as index_file:
            animations = json.load(index_file)
    except Exception:
        animations = {}
    animations.setdefault(args.character, {})[args.action] = {
        "sheet": "anim/" + sheet_name, "frames": int(count), "columns": columns, "rows": rows,
        "fps": round(play_fps, 2), "facing": args.facing, "aspect": round(tile_width / tile_height, 4),
    }
    with open(index_path, "w") as index_file:
        json.dump(animations, index_file, indent=2)
    # The page reads the sheets as data URLs: a picture loaded from a file:// path would
    # block the pixel access used to make its white background transparent.
    embedded = {}
    for character, actions in animations.items():
        for action, clip in actions.items():
            with open(os.path.join(SUPPORT_WEB, clip["sheet"]), "rb") as sheet_file:
                data = "data:image/png;base64," + base64.b64encode(sheet_file.read()).decode()
            embedded.setdefault(character, {})[action] = dict(clip, sheet=data)
    with open(os.path.join(SUPPORT_WEB, "animations.js"), "w") as script_file:
        script_file.write("window.BUDDY_ANIMATIONS = " + json.dumps(embedded) + ";\n")
    print(f"{args.character} {args.action}: {count} frames at {play_fps:.1f} fps, "
          f"{columns}x{rows} sheet -> {os.path.join(anim_directory, sheet_name)}")


if __name__ == "__main__":
    main()
