#!/usr/bin/env python3

import json
import shutil
import sys
from pathlib import Path
from datetime import datetime

from PIL import Image, ImageOps, features

ROOT = Path(__file__).resolve().parent
MEDIA = ROOT / "media"
THUMBS = ROOT / "thumbnails"
TEMP = ROOT.parent / "open-exercises-temp"
BACKUP = ROOT.parent / (
    "open-exercises-original-backup-" +
    datetime.now().strftime("%Y%m%d-%H%M%S")
)

SIZE = (180, 180)
QUALITY = 75
THUMB_QUALITY = 80


def make_frame(frame):
    frame = frame.convert("RGBA")
    frame = ImageOps.contain(
        frame, SIZE, method=Image.Resampling.LANCZOS
    )

    canvas = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    x = (SIZE[0] - frame.width) // 2
    y = (SIZE[1] - frame.height) // 2
    canvas.alpha_composite(frame, (x, y))

    return canvas


def process_animation(source, output, thumbnail):
    im = Image.open(source)

    original_frames = im.n_frames
    loop = im.info.get("loop", 0)

    frames = []
    durations = []

    for i in range(original_frames):
        im.seek(i)

        duration = im.info.get("duration", 100)
        durations.append(duration if duration else 100)

        frames.append(make_frame(im))

    # Save the full animation.
    frames[0].save(
        output,
        format="WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=loop,
        quality=QUALITY,
        method=6
    )

    # Generate a static thumbnail from the first frame.
    frames[0].save(
        thumbnail,
        format="WEBP",
        quality=THUMB_QUALITY,
        method=6
    )

    # Verify the animation was preserved.
    check = Image.open(output)

    if check.n_frames != original_frames:
        raise RuntimeError(
            f"Frame count changed: {original_frames} -> {check.n_frames}"
        )

    if check.size != SIZE:
        raise RuntimeError(
            f"Incorrect dimensions: {check.size}"
        )

    if not features.check("webp_anim") and original_frames > 1:
        raise RuntimeError("Animated WebP support unavailable")

    thumb_check = Image.open(thumbnail)

    if thumb_check.size != SIZE:
        raise RuntimeError("Thumbnail dimensions incorrect")

    return original_frames


def main():
    if not features.check("webp"):
        sys.exit("ERROR: Pillow does not support WebP.")

    if not features.check("webp_anim"):
        sys.exit("ERROR: Pillow does not support animated WebP.")

    originals = sorted(MEDIA.glob("*.webp"))
    gifs = sorted(MEDIA.glob("*.gif"))

    if not originals:
        sys.exit("ERROR: No WebP files found.")

    print(f"Found {len(originals)} WebP files.")
    print(f"Found {len(gifs)} GIF files.")

    # Make a fresh backup before processing.
    if BACKUP.exists():
        sys.exit("Backup directory already exists. Aborting.")

    BACKUP.mkdir(parents=True)
    shutil.copytree(MEDIA, BACKUP / "media")

    zh = ROOT / "locales" / "zh-Hans"
    if zh.exists():
        shutil.copytree(zh, BACKUP / "zh-Hans")

    print(f"Backup created: {BACKUP}")

    # All converted files are staged outside the original media folder.
    shutil.rmtree(TEMP, ignore_errors=True)
    TEMP.mkdir(parents=True)

    staged_thumbs = TEMP / "thumbnails"
    staged_thumbs.mkdir()

    total_before = sum(p.stat().st_size for p in originals)
    total_after = 0
    successful = 0
    failures = []
    total_frames = 0

    print("\nStarting Pillow animation conversion...\n")

    for number, original in enumerate(originals, 1):
        output = TEMP / original.name
        thumbnail = staged_thumbs / f"{original.stem}.webp"

        try:
            frame_count = process_animation(
                original, output, thumbnail
            )

            total_after += output.stat().st_size
            total_frames += frame_count
            successful += 1

            if number % 25 == 0 or number == len(originals):
                print(
                    f"Processed {number}/{len(originals)} "
                    f"({successful} successful)"
                )

        except Exception as error:
            failures.append((original.name, str(error)))
            print(f"FAILED: {original.name}: {error}")

    # Do not replace any originals if even one file failed.
    if failures:
        print("\nPROCESSING FAILED. Originals have not been replaced.")
        for name, error in failures:
            print(f"{name}: {error}")

        print(f"\nBackup: {BACKUP}")
        print(f"Temporary files: {TEMP}")
        sys.exit(1)

    print("\nAll animations passed verification.")
    print("Now installing the verified files...")

    # Replace original animations only after ALL files pass.
    for original in originals:
        shutil.copy2(TEMP / original.name, original)

    # Install the verified thumbnails.
    shutil.rmtree(THUMBS, ignore_errors=True)
    shutil.copytree(staged_thumbs, THUMBS)

    # Remove GIFs only after successful conversion.
    for gif in gifs:
        gif.unlink()

    # Remove Chinese language files.
    if zh.exists():
        shutil.rmtree(zh)

    zh_readme = ROOT / "README.zh-Hans.md"
    if zh_readme.exists():
        zh_readme.unlink()

    # Update metadata.
    meta_path = ROOT / "meta.json"
    meta = json.loads(meta_path.read_text())

    meta["repository"] = (
        "https://github.com/Ivan-Moller/open-exercises-dataset"
    )
    meta["languages"] = ["en"]
    meta["attribution"] = (
        "Based on Open Exercises Dataset by Laurent Wu, "
        "https://github.com/laurentwu/open-exercises-dataset, "
        "licensed under CC BY 4.0 "
        "(https://creativecommons.org/licenses/by/4.0/). "
        "Modified by Ivan Moller: Chinese translations removed, "
        "GIF files removed, WebP animations resized and compressed, "
        "and static thumbnails generated."
    )

    meta_path.write_text(json.dumps(meta, indent=2) + "\n")

    # Update build script.
    build_path = ROOT / "tools" / "build.mjs"
    build = build_path.read_text()

    old = 'media: { gif: "media/{id}.gif", webp: "media/{id}.webp" },'
    new = (
        'media: Object.fromEntries('
        '[...new Set([...mediaPaths.values()].flatMap(Object.keys))]'
        '.map((format) => [format, `media/{id}.${format}`])'
        '),'
    )

    old_copy = (
        'if (result.media.length > 0) cpSync(join(root, "media"), '
        'join(out, "media"), { recursive: true });'
    )

    new_copy = old_copy + '''
  if (existsSync(join(root, "thumbnails"))) {
    cpSync(join(root, "thumbnails"), join(out, "thumbnails"), { recursive: true });
  }'''

    if old not in build:
        sys.exit("ERROR: Could not find expected media configuration.")

    if old_copy not in build:
        sys.exit("ERROR: Could not find expected media copy operation.")

    build = build.replace(old, new)
    build = build.replace(old_copy, new_copy)
    build_path.write_text(build)

    # Update package repository.
    package_path = ROOT / "package.json"
    package = json.loads(package_path.read_text())
    package["repository"]["url"] = (
        "git+https://github.com/Ivan-Moller/open-exercises-dataset.git"
    )
    package_path.write_text(json.dumps(package, indent=2) + "\n")

    # Update README.
    readme = """# Open Exercises Dataset — Optimised Fork

English-only, optimised fork of the Open Exercises Dataset.

## Changes

- Chinese translations removed.
- GIF animations removed.
- WebP animations resized to 180 × 180.
- Animated WebP files compressed.
- Static WebP thumbnails generated.
- Original exercise IDs, English instructions and anatomical data retained.

## Repository layout

- `exercises/` — exercise facts.
- `locales/en/` — English names, instructions and tips.
- `taxonomy.json` — exercise classifications.
- `media/` — compressed animated WebP files.
- `thumbnails/` — static WebP previews.
- `schema/` — dataset schemas.
- `tools/` — validation and build tools.

## Media paths

Animated image: `media/<id>.webp`

Static thumbnail: `thumbnails/<id>.webp`

## Attribution and licensing

Based on Open Exercises Dataset by Laurent Wu:
https://github.com/laurentwu/open-exercises-dataset

Licensed under CC BY 4.0:
https://creativecommons.org/licenses/by/4.0/

This fork has been modified. Changes include removing Chinese
translations and GIF files, resizing and compressing WebP animations,
and generating static thumbnails.

The original dataset licence and attribution are retained.
Tools and site code remain subject to their original MIT licence.

## Build

Requires Node.js 24 or later.

    npm install
    npm run check
    npm run build
"""

    (ROOT / "README.md").write_text(readme)

    shutil.rmtree(TEMP, ignore_errors=True)

    print("\n========== OPTIMISATION COMPLETE ==========")
    print(f"Animations processed: {successful}")
    print(f"Total animation frames: {total_frames}")
    print(f"Thumbnails generated: {successful}")
    print(f"GIFs removed: {len(gifs)}")
    print("Chinese translations removed.")
    print(f"Original WebP size: {total_before / 1024 / 1024:.2f} MB")
    print(f"Optimised WebP size: {total_after / 1024 / 1024:.2f} MB")

    saving = (1 - total_after / total_before) * 100
    print(f"Media size change: {saving:.1f}%")
    print(f"Original backup: {BACKUP}")


if __name__ == "__main__":
    main()
