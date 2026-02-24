# Prompt A: Sobel Edge Detection ASCII

Build a web app that converts YouTube videos into ASCII animations using edge detection as the primary conversion strategy.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video with `yt-dlp`, extracts audio and frames with `ffmpeg`, converts each frame to ASCII art, and streams progress to a single-page dark-themed frontend that plays the ASCII animation synced to the audio.

## Conversion Approach: Edge-Driven Character Selection

Instead of mapping brightness to characters, this approach detects **edges** in each frame and selects characters based on edge direction and strength.

1. Convert each frame to grayscale.
2. Apply Sobel filters in X and Y directions to compute gradient magnitude and angle at each pixel.
3. Downsample the gradient field to the target ASCII grid resolution.
4. For each cell in the grid:
   - If gradient magnitude is below a threshold → use a density-based fill character (space, `.`, `+`, `#` based on average brightness).
   - If gradient magnitude is above the threshold → select a directional character based on the gradient angle:
     - Near 0° or 180° (horizontal edge): `—` or `-`
     - Near 90° or 270° (vertical edge): `|`
     - Near 45°: `/`
     - Near 135°: `\`
     - Strong corners (high magnitude in both X and Y): `+`
   - Scale character weight by gradient magnitude: weak edges get `.` or `:`, strong edges get `#` or `@`.

This produces ASCII art that emphasizes contours and outlines rather than flat tonal fills, giving a sketch-like appearance.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow, NumPy/SciPy for Sobel filtering
- **Streaming**: NDJSON progress updates from server to browser
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` tag ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS extraction
