# Prompt C: Floyd-Steinberg Dithered ASCII

Build a web app that converts YouTube videos into ASCII animations using error-diffusion dithering adapted to the character domain.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to ASCII using dithering, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Error-Diffusion Dithering in Character Space

Standard ASCII converters pick the closest-brightness character per cell independently. This creates banding — visible jumps between character tiers. This approach applies Floyd-Steinberg error diffusion to produce smoother tonal gradients.

1. Convert each frame to grayscale and downsample to the ASCII grid resolution.
2. Define a character palette ordered by visual density (measured by counting lit pixels when each character is rasterized): ` `, `.`, `:`, `-`, `+`, `=`, `o`, `O`, `#`, `@`. Assign each a density value 0–255.
3. Process pixels left-to-right, top-to-bottom:
   - For the current pixel, find the character whose density value is nearest to the current pixel value.
   - Compute the quantization error: `error = pixel_value - chosen_character_density`.
   - Diffuse the error to neighboring pixels using Floyd-Steinberg weights:
     - Right neighbor: +7/16 of error
     - Below-left: +3/16
     - Below: +5/16
     - Below-right: +1/16
4. This causes areas between two character tiers to alternate characters in a pattern that averages to the correct brightness, just like how dithering works in 1-bit images.

The result is ASCII art with much smoother tonal gradients than standard quantized approaches. Subtle shading (shadows, skin tones, gradients) that would normally be lost to banding becomes visible as dithered patterns.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), Pillow, NumPy
- **Character density calibration**: Rasterize each character to a small bitmap at startup and count lit pixels to get true density values rather than guessing
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
