# Open Exercises Dataset — Optimised Fork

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
