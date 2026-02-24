# Prompt H: Contour Tracing Stroke ASCII

Build a web app that converts YouTube videos into ASCII animations by detecting and tracing contours, then rendering them as directional stroke characters.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to contour-based ASCII, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Contour Detection and Directional Stroke Rendering

Rather than filling every cell with a brightness-mapped character, this approach finds the outlines of objects and renders them as line-drawing characters, leaving the interior regions mostly empty or lightly filled.

1. Convert each frame to grayscale.
2. Apply adaptive thresholding (or Canny edge detection via OpenCV) to produce a binary edge map.
3. Find contours using OpenCV's `findContours`.
4. Create a blank ASCII grid (filled with spaces).
5. For each contour point, determine which ASCII cell it falls in and the local tangent direction of the contour at that point:
   - Horizontal tangent: `-`
   - Vertical tangent: `|`
   - 45° tangent: `/`
   - 135° tangent: `\`
   - Sharp corners (high curvature): `+`
   - Endpoints or junctions: `*`
6. For interior regions (areas enclosed by contours), apply a light brightness-based fill using low-weight characters (`.`, `:`, `·`) to provide some tonal context without overwhelming the contour lines.
7. The contour tangent is computed from the difference vector between adjacent contour points, quantized to the nearest 45° increment.

This produces ASCII art with a clean line-drawing aesthetic — objects have visible outlines traced with appropriate stroke characters, interiors are subtly shaded, and the overall effect resembles a pen sketch rather than a halftone print.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), OpenCV (contour detection, adaptive threshold), NumPy
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
