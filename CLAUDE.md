# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

A Flask web app that converts YouTube videos into "3D structural ASCII" animations played in the browser with synced audio. Users paste a YouTube URL, optionally specify start/end timestamps, and the server downloads the video, extracts frames and audio, converts each frame to ASCII art, then streams everything back to a single-page frontend that plays the ASCII sequence synced to the audio track.

## Running

```bash
# Activate the virtualenv (two venvs exist; 'venv' has the dependencies)
source venv/bin/activate

# Run the server
python app.py
# Serves on http://0.0.0.0:5000
```

**System dependency:** `ffmpeg` must be installed and on PATH (used for audio extraction and frame splitting).

## Architecture

The entire app is two files at the root:

- **`app.py`** — Flask backend. Single `/api/convert` POST endpoint that streams NDJSON progress events. Pipeline: yt-dlp download → ffmpeg audio extract → ffmpeg frame extract at 10 FPS → 3D ASCII conversion per frame → stream all frames + audio URL back to client.
- **`index.html`** — Self-contained frontend (HTML/CSS/JS, no build step). Reads the NDJSON stream, updates a progress bar, then plays ASCII frames in a `<pre>` tag synced to an `<audio>` element via `requestAnimationFrame`.

### 3D ASCII Mapping (`get_char_3d` / `image_to_ascii_3d`)

The core algorithm in `app.py` analyzes 2x2 pixel blocks from grayscale frames. Each block produces three values:
- **density** — average brightness (maps to character "weight": space → `-` → `O` → `#` → `@`)
- **x_bias** — left vs right brightness difference (maps to directional chars like `(`, `)`, `K`, `R`)
- **y_bias** — top vs bottom brightness difference (maps to `^`, `_`, `9`, `6`, `M`, `W`)

### Temp Files

The server writes to `temp_video.*`, `static/frames/`, and `static/audio/` in the working directory. These are cleaned up at the start of each conversion.

## Derivative Versions

The `prompts/` directory contains prompt variations (ga, gb, gc, g3) used to generate alternative implementations. The `deriv/` directory contains those generated implementations, each with its own `app.py` and `index.html`. These are experimental variants of the root app — the root files are the canonical version.

## Key Dependencies

Flask, yt-dlp, Pillow, NumPy (all in `venv/`). Python 3.12.
