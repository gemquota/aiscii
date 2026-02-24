# Prompt E: HSV Color-Channel ASCII

Build a web app that converts YouTube videos into ASCII animations by analyzing color information, not just luminance.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to color-aware ASCII, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: HSV-Driven Character and Color Mapping

Standard converters discard color immediately by converting to grayscale. This approach converts to HSV (Hue, Saturation, Value) and uses all three channels to drive both character selection and ANSI color output.

1. Convert each frame to HSV color space.
2. Downsample to the ASCII grid resolution (average H, S, V per cell).
3. For each cell:
   - **Value (brightness)** → character weight: ` `, `.`, `:`, `*`, `o`, `O`, `8`, `#`, `@` from dark to bright.
   - **Saturation** → character complexity:
     - Low saturation (gray/desaturated): use simple geometric characters (`.`, `-`, `+`, `O`).
     - High saturation (vivid color): use more visually dense characters (`%`, `$`, `&`, `#`, `@`).
   - **Hue** → ANSI color code: map hue angle to the nearest ANSI 256-color value. Apply as a foreground color escape sequence around the character.
4. Output each line as a string with embedded ANSI escape codes for color.

The frontend renders the ANSI-colored output in a `<pre>` tag by parsing escape sequences into `<span>` tags with inline CSS color. This produces ASCII art that preserves the color palette of the original video — blue skies stay blue, red objects stay red — which is impossible with grayscale-only converters.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow, NumPy
- **Color mapping**: HSV hue to ANSI 256-color palette
- **Frontend ANSI parser**: JavaScript function that converts ANSI escape codes to colored `<span>` elements
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, colored `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
