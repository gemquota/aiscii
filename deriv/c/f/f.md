# Prompt F: Patch Codebook ASCII

Build a web app that converts YouTube videos into ASCII animations using a learned codebook that matches image patches to the most visually similar characters.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to ASCII using patch matching, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Character Patch Codebook via SSIM Matching

Instead of hand-crafted rules mapping brightness or edges to characters, this approach pre-renders every printable ASCII character into a small bitmap and finds the character whose rendered bitmap is most visually similar to each patch of the source image.

1. **Codebook generation** (once at startup):
   - Render each printable ASCII character (32–126) into a small grayscale bitmap (e.g., 8x12 pixels) using a monospace font via Pillow's `ImageFont`/`ImageDraw`.
   - Store these as the codebook — an array of 95 reference patches.

2. **Frame conversion**:
   - Convert each frame to grayscale.
   - Divide into a grid of patches matching the codebook patch size (8x12 pixels each).
   - For each source patch, compare against all 95 codebook entries using SSIM (Structural Similarity Index) rather than simple MSE. SSIM captures perceptual similarity better — it considers luminance, contrast, and structure.
   - Select the character with the highest SSIM score.

3. **Optimization**: Precompute normalized codebook patches. Use vectorized NumPy operations to compute SSIM across all candidates in a single batch per source patch.

This produces ASCII art where each character is chosen because it actually _looks like_ the image region it represents, not because of a hand-tuned brightness table. Characters like `(`, `7`, `T` get used in places where their visual shape genuinely matches the source geometry.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow (for font rendering), NumPy, scikit-image (`skimage.metrics.structural_similarity`) or manual SSIM implementation
- **Font**: Any monospace TTF font (fallback to Pillow's built-in bitmap font)
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
