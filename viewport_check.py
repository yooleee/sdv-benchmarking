"""Capture and inspect a synchronized paused viewport without making model requests.

The mod's capture_viewport endpoint pairs a final composited PNG with unchanged
before/after draw state. Artifacts are local evidence, never automatic model input.
Run `capture DIRECTORY` against the rebuilt mod, or `render DIRECTORY` offline.
"""

import argparse
import base64
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import time

from PIL import Image, ImageDraw

from parsnip import TrialError
from pilot import PilotClient, view


def validate_bundle(bundle):
    """Validate a rendered observation/PNG pair and return its projected world and bytes.

    Args:
        bundle: Decoded capture_viewport response with observation and image records.

    Returns:
        (world, png) after checking capture identity, phase, hash, and image dimensions.

    Why:
        A plausible screenshot is not synchronization evidence unless it is bound
        to the exact structured capture and its recorded rendering geometry.
    """
    try:
        if "error" in bundle:
            raise TrialError(f"Viewport capture rejected: {bundle['error']}.")
        world = view(bundle["observation"])
        coverage, image = world["coverage"], bundle["image"]
        if (coverage["capture_phase"] != "rendered" or image["phase"] != "rendered"
                or image["capture_id"] != coverage["capture_id"]):
            raise TrialError("Screenshot and observation capture identities differ.")
        png = base64.b64decode(image["png"], validate=True)
        if sha256(png).hexdigest() != image["sha256"]:
            raise TrialError("Screenshot hash differs from its capture metadata.")
        with Image.open(BytesIO(png)) as frame:
            if (frame.format != "PNG" or list(frame.size) != coverage["framebuffer_size"]
                    or list(frame.size) != [image["width"], image["height"]]):
                raise TrialError("Screenshot dimensions differ from its capture metadata.")
            frame.verify()
        return world, png
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise TrialError("Malformed synchronized capture bundle.") from exc


def tile_rectangle(coverage, position):
    """Map one absolute ground tile to its floating-point screenshot rectangle.

    Args:
        coverage: Validated camera geometry, including world zoom and tile size.
        position: Absolute integer [x, y] tile coordinates.

    Returns:
        (left, top, right, bottom) in final framebuffer pixels, before clipping.

    Why:
        World coordinates subtract the camera origin before scaling. UI scale
        affects menus and HUD elements, not the world tile grid.
    """
    x, y = position
    left, top, _, _ = coverage["viewport"]
    size, zoom = coverage["tile_size"], coverage["zoom"]
    return ((x * size - left) * zoom, (y * size - top) * zoom,
            ((x + 1) * size - left) * zoom, ((y + 1) * size - top) * zoom)


def render_overlay(world, png):
    """Draw tile boundaries on a copy of the frame and summarize inspectable coverage.

    Args:
        world: Projected, versioned observation from the capture bundle.
        png: Unmodified final framebuffer PNG bytes.

    Returns:
        (PIL image, report) with tile coordinates, passability, exits, and partial tiles.

    Why:
        The overlay exposes geometric disagreements without replacing the original
        screenshot. Semantic labels remain annotations, not pixel-visibility claims.
    """
    coverage = world["coverage"]
    image = Image.open(BytesIO(png)).convert("RGB")
    draw = ImageDraw.Draw(image)
    width, height = image.size
    partial, hidden, boundary = [], [], []
    ground = 0
    for tile in world["tiles"]:
        is_boundary = tile.get("visibility_basis") == "boundary_entrance"
        position = tile["anchor"] if is_boundary else tile["position"]
        left, top, right, bottom = tile_rectangle(coverage, position)
        if is_boundary:
            boundary.append(tile)
        else:
            ground += 1
            if right <= 0 or bottom <= 0 or left >= width or top >= height:
                hidden.append(position)
                continue
            if left < 0 or top < 0 or right > width or bottom > height:
                partial.append(position)
        box = (max(0, left), max(0, top), min(width - 1, right), min(height - 1, bottom))
        if box[0] > box[2] or box[1] > box[3]:
            continue
        color = "#ffd34d" if "exit" in tile else "#ff7777" if tile.get("static_passable") is False else "#7de6ea"
        draw.rectangle(box, outline=color, width=2 if "exit" in tile else 1)
        label = f"{tile['position'][0]},{tile['position'][1]}"
        if "exit" in tile:
            label += " " + tile["exit"]
        if box[3] - box[1] >= 12:
            draw.text((box[0] + 2, box[1] + 2), label, fill=color, stroke_width=1, stroke_fill="black")
    result = Image.new("RGB", (width, height + 48), "#18222b")
    result.paste(image, (0, 0))
    footer = ImageDraw.Draw(result)
    footer.text((6, height + 5), f"{world['location']}  player {world['position']}  {coverage['mode']}  zoom {coverage['zoom']}  UI {coverage['ui_scale']}", fill="white")
    footer.text((6, height + 23), "Cyan: ground grid | Red: static blocked | Yellow: exit/anchor | Ground coverage ignores sprite/HUD occlusion", fill="white")
    report = {"capture_id": coverage["capture_id"], "coverage": coverage,
              "ground_tiles": ground, "partial_tiles": partial,
              "raster_hidden_tiles": hidden, "boundary_exits": boundary,
              "exits": [t for t in world["tiles"] if "exit" in t],
              "world_json_bytes": len(json.dumps(world).encode()),
              "visual_alignment": "requires inspection"}
    return result, report


def capture(client, directory, *, mode="viewport", keep_paused=False):
    """Capture one paused frame into a new directory, then resume unless explicitly retained.

    Args:
        client: Local game client. No model/provider client is used.
        directory: New artifact directory, never an existing result to overwrite.
        mode: viewport or radius3 spatial treatment.
        keep_paused: Leave a successful capture paused for native screenshot comparison.

    Returns:
        The coverage report written beside raw/projected state, PNG, and overlay.

    Why:
        A single bundle binds evidence to a frame. Only frame-change races are retried,
        at most three times, and every failure attempts to release the game pause.
    """
    if mode not in ("viewport", "radius3"):
        raise ValueError("Unknown capture mode.")
    directory = Path(directory)
    if directory.exists():
        raise FileExistsError(directory)
    succeeded = False
    started = time.perf_counter()
    try:
        client.pause_game()
        for attempt in range(3):
            bundle = json.loads(client._post_message(f"capture_viewport%{mode}"))
            if bundle.get("error") != "frame_changed" or attempt == 2:
                break
        world, png = validate_bundle(bundle)
        if world["coverage"]["mode"] != mode:
            raise TrialError("Capture observation mode differs from the requested mode.")
        overlay, report = render_overlay(world, png)
        report.update(utc=datetime.now(timezone.utc).isoformat(), capture_ms=round((time.perf_counter() - started) * 1000, 2),
                      attempts=attempt + 1, image_sha256=sha256(png).hexdigest(), paused_after_capture=keep_paused)
        directory.mkdir(parents=True)
        (directory / "frame.png").write_bytes(png)
        overlay.save(directory / "overlay.png")
        # Store the PNG once. The JSON keeps its hash and same-frame identity.
        bundle["image"].pop("png")
        for name, data in (("capture.json", bundle), ("world.json", world), ("report.json", report)):
            (directory / name).write_text(json.dumps(data, indent=2) + "\n")
        succeeded = True
        return report
    finally:
        if not succeeded or not keep_paused:
            client.resume_game()


def main():
    """Capture a live frame or regenerate its overlay offline, without provider access."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("capture", "render"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--port", type=int, default=10783)
    parser.add_argument("--mode", choices=("viewport", "radius3"), default="viewport")
    parser.add_argument("--keep-paused", action="store_true", help="retain pause after success for native screenshot comparison")
    args = parser.parse_args()
    if args.command == "capture":
        report = capture(PilotClient(args.port), args.directory, mode=args.mode, keep_paused=args.keep_paused)
    else:
        bundle = json.loads((args.directory / "capture.json").read_text())
        bundle["image"]["png"] = base64.b64encode((args.directory / "frame.png").read_bytes()).decode()
        world, png = validate_bundle(bundle)
        overlay, report = render_overlay(world, png)
        overlay.save(args.directory / "overlay.png")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
