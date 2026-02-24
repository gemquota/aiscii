# Prompt I: Multi-Scale Pyramid ASCII

Build a web app that converts YouTube videos into ASCII animations by analyzing the image at multiple resolutions and combining the results.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to multi-scale ASCII, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Gaussian Pyramid Multi-Scale Decomposition

Standard converters analyze the image at one resolution. This approach builds a Gaussian pyramid (multiple downsampled versions) and uses each level to capture different spatial frequencies, then combines them into a single ASCII output where broad structure and fine detail coexist.

1. Convert each frame to grayscale.
2. Build a 3-level Gaussian pyramid:
   - **Level 0 (fine)**: Original resolution, captures edges and fine detail.
   - **Level 1 (medium)**: 2x downsampled, captures mid-scale features.
   - **Level 2 (coarse)**: 4x downsampled, captures broad tonal regions.
3. Compute a Laplacian pyramid by subtracting adjacent Gaussian levels. Each Laplacian level isolates a specific frequency band.
4. For each ASCII grid cell:
   - **Coarse level (Level 2)**: Determines the base character weight. Dark regions → space, bright → `O`, very bright → `@`. This establishes the overall tonal structure.
   - **Medium level (Level 1)**: Modulates the base. If significant medium-frequency energy exists, shift toward more structured characters (`#`, `=`, `+`). If flat, keep the base character.
   - **Fine level (Level 0)**: If high-frequency energy is present, swap to detailed characters (`%`, `$`, `&`, `W`). If absent, keep the smoother character from the previous step.
5. The final character is selected by walking from coarse to fine: each level can promote a simple character to a more complex one if detail exists at that scale, but never simplify.

This produces ASCII art where large smooth areas (sky, walls) remain clean with simple characters while detailed areas (faces, text, foliage) get progressively more complex characters — mirroring how human vision processes scenes at multiple scales.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow, NumPy, OpenCV or SciPy for Gaussian pyramid construction
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
