# Prompt B: DCT Frequency-Domain ASCII

Build a web app that converts YouTube videos into ASCII animations by analyzing the frequency content of image blocks.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to ASCII art using frequency analysis, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Discrete Cosine Transform Block Analysis

This approach treats each cell of the ASCII grid as a frequency domain problem, similar to how JPEG compression works.

1. Convert each frame to grayscale and divide it into NxN blocks (one block per ASCII cell, e.g. 8x8 pixels per cell).
2. Apply a 2D DCT (Discrete Cosine Transform) to each block.
3. Analyze the DCT coefficients:
   - **DC component** (top-left coefficient): overall brightness of the block → determines character weight (space for dark, `@` for bright).
   - **Low-frequency AC energy**: smooth gradients → use rounded characters (`O`, `0`, `o`, `Q`).
   - **High-frequency AC energy**: sharp detail/texture → use complex characters (`#`, `%`, `&`, `$`, `W`, `M`).
   - **Horizontal-dominant frequency**: use `=`, `-`, `~`.
   - **Vertical-dominant frequency**: use `|`, `!`, `I`.
   - **Diagonal-dominant frequency**: use `/`, `\`, `X`.
4. The ratio of high-frequency to low-frequency energy determines whether a block looks "smooth" or "textured", and the character is chosen accordingly.

This produces ASCII art where smooth areas (sky, skin) get simple characters and textured areas (hair, foliage, fabric) get visually busy characters, preserving the perceptual texture of the original.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow, NumPy or SciPy (`scipy.fft.dctn`)
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
