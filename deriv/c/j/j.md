# Prompt J: Gradient Field Vector ASCII

Build a web app that converts YouTube videos into ASCII animations by computing the gradient vector field and mapping both magnitude and direction to characters.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to gradient-based ASCII, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Gradient Magnitude + Direction Field Mapping

This approach computes the image gradient at every point and uses both the strength and direction of intensity change to select characters. Unlike simple edge detection (which produces binary edge/no-edge), this preserves the full continuous gradient field.

1. Convert each frame to grayscale.
2. Compute gradient components using Scharr operators (more rotationally accurate than Sobel):
   - `Gx` = horizontal gradient (intensity change left-to-right)
   - `Gy` = vertical gradient (intensity change top-to-bottom)
3. For each cell in the ASCII grid, compute:
   - **Magnitude**: `sqrt(Gx² + Gy²)` averaged over the cell — how rapidly intensity changes.
   - **Direction**: `atan2(Gy, Gx)` — the dominant direction of intensity change.
   - **Mean brightness**: average pixel value for base tonal information.
4. Character selection uses a tiered system:
   - **Flat regions** (very low magnitude): select purely by brightness: ` `, `.`, `o`, `O`, `@`.
   - **Weak gradient**: select by direction with lightweight characters:
     - 0° (horizontal change): `~`
     - 45°: `,`
     - 90° (vertical change): `:`
     - 135°: `` ` ``
   - **Moderate gradient**: select by direction with medium characters:
     - 0°: `=`
     - 45°: `/`
     - 90°: `|`
     - 135°: `\`
   - **Strong gradient**: select by direction with heavy characters:
     - 0°: `#`
     - 45°: `%`
     - 90°: `M`
     - 135°: `W`
   - **Maximum gradient** (sharp boundaries): `@` regardless of direction.

5. Coherence filter: for each cell, check if neighboring cells share a similar gradient direction. If yes, reinforce the directional character. If the cell is an isolated spike, fall back to brightness mapping (it's likely noise, not a real feature).

This produces ASCII art where smooth gradients (sunset, shadows) are rendered with subtle oriented characters while sharp boundaries (object edges, text) get strong directional strokes, creating a result that captures both tone and structure.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow, NumPy (Scharr via manual convolution or OpenCV)
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
