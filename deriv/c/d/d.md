# Prompt D: Optical Flow Motion-Aware ASCII

Build a web app that converts YouTube videos into ASCII animations where the conversion is aware of motion between frames, not just static brightness.

## Application

A Flask backend accepts a YouTube URL (with optional start/end timestamps), downloads the video, extracts audio and frames, converts each frame to motion-aware ASCII, and streams progress to a dark-themed single-page frontend that plays the animation synced to audio.

## Conversion Approach: Optical Flow Influenced Character Selection

Most ASCII converters process each frame independently. This approach computes optical flow between consecutive frames and uses motion information to select characters that convey movement.

1. Convert each frame to grayscale. For each consecutive pair of frames, compute dense optical flow (Farneback method via OpenCV).
2. For each cell in the ASCII grid, extract:
   - **Brightness**: average pixel value in the cell (standard tonal mapping).
   - **Flow magnitude**: how much motion is happening in this cell.
   - **Flow direction**: which direction things are moving.
3. Character selection logic:
   - **Static areas** (low flow magnitude): use standard density characters (` `, `.`, `o`, `O`, `#`, `@`) based on brightness.
   - **Moving areas** (high flow magnitude): override with directional motion characters based on flow direction:
     - Rightward motion: `>`, `»`, `→`
     - Leftward motion: `<`, `«`, `←`
     - Upward motion: `^`, `↑`
     - Downward motion: `v`, `↓`
     - Diagonal motion: `/`, `\`
   - **High-speed areas** (very high flow magnitude): use streaking characters like `~`, `=`, `-` repeated to suggest motion blur.
4. For the first frame (no previous frame for flow), fall back to pure brightness mapping.

This creates ASCII animations where static backgrounds use traditional density mapping but moving objects leave visible directional traces, giving a sense of velocity and direction absent from standard converters.

## Technical Requirements

- **Backend**: Flask, `yt-dlp`, `ffmpeg` (subprocess), OpenCV (`cv2.calcOpticalFlowFarneback`), NumPy
- **Streaming**: NDJSON progress updates
- **Frontend**: Single HTML file, dark theme, progress bar, `<pre>` ASCII display synced to `<audio>` via `requestAnimationFrame`
- **Frame rate**: 10 FPS
