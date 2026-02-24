# Prompt A: Technical Specification

Implement a YouTube-to-ASCII converter web application using Flask.

### Backend (app.py):
- **Dependencies**: `flask`, `yt-dlp`, `pillow`, `numpy`.
- **Media Pipeline**: 
    - Use `yt-dlp` to download video. Handle optional `start` and `end` times via `download_ranges`.
    - Use `ffmpeg` to extract audio (`static/audio/track.mp3`) and frames (`static/frames/`) at 10 FPS.
- **3D Mapping Algorithm**:
    - Process frames by analyzing 2x2 pixel blocks.
    - Calculate `density` (avg brightness), `x_bias` (horizontal mass distribution), and `y_bias` (vertical mass distribution).
    - Map to characters: ` ` (empty), `^/_/()/ -` (edges), `9/6/K/R/O` (mid-density structure), `M/W/#` (high-density), and `@` (solid).
- **Streaming**: Use `application/x-ndjson` to stream status updates and progress to the frontend.

### Frontend (index.html):
- Single-page UI with a dark theme (`#0f0f0f`).
- Inputs for URL, Start, and End times.
- Progress bar and discrete step logging (Download, Audio, Frames).
- ASCII player using `pre` tag, synced to audio via `requestAnimationFrame` and `audio.currentTime`.
