# Prompt G: Local Entropy Texture ASCII

Build a web app that converts YouTube videos into ASCII animations by measuring the local entropy (information density) of image regions.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to ASCII using entropy analysis, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Entropy-Driven Texture Mapping

This approach measures how much "information" each region of the image contains by computing local entropy (from information theory). Flat, uniform areas have low entropy. Textured, detailed areas have high entropy.

1. Convert each frame to grayscale.
2. For each cell in the ASCII grid (a block of pixels):
   - Compute a local histogram of pixel values within the block.
   - Calculate Shannon entropy: `H = -Σ p(x) * log2(p(x))` where p(x) is the probability of each intensity level.
   - Also compute the mean brightness of the block.
3. Map the two values to characters using a 2D selection scheme:
   - **Low entropy + dark**: ` ` (space) — uniform dark areas like backgrounds.
   - **Low entropy + bright**: `O`, `0`, `o` — uniform bright areas like sky or walls.
   - **Medium entropy + dark**: `.`, `:`, `;` — subtle texture in shadows.
   - **Medium entropy + bright**: `+`, `=`, `*` — moderate detail in lit areas.
   - **High entropy + dark**: `#`, `%`, `&` — complex dark texture (hair, foliage in shadow).
   - **High entropy + bright**: `@`, `$`, `W`, `M` — complex bright texture (sparkling water, detailed fabric).
4. The entropy dimension captures texture complexity independently from brightness, so two areas with the same average brightness but different detail levels get different characters.

This produces ASCII art that preserves the textural feel of the original — smooth surfaces look smooth, rough surfaces look rough — rather than just mapping everything to a brightness ramp.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow, NumPy, SciPy (`scipy.stats.entropy`) or manual Shannon entropy calculation
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
