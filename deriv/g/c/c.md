# Prompt C: The "Structural Mass" ASCII Vision

"I want a high-performance YouTube-to-ASCII engine that feels like it's 'deconstructing' the video's structure.

**The Vision:**
A Flask-powered system that doesn't just render images into dots, but analyzes the *mass* within each 2x2 pixel cluster to choose the most structurally accurate character.

**Requirements:**
- **The Engine**: Use `yt-dlp` and `ffmpeg` for robust media handling. Implement the ASCII conversion loop in Python using `NumPy` for speed.
- **The Pipeline**: Every step must be communicated to the frontend via a streaming JSON connection so the user sees exactly what's happening (Downloading -> Audio -> Frames -> Mapping).
- **The Aesthetic**: A polished, minimalist single-page application. The ASCII should play in a centered `pre` block, synced to the audio track using the browser's animation frame loop for maximum smoothness.
- **The Twist**: Characters should be chosen based on bias (e.g., if a block is heavier at the top, use '9'; if it's heavier at the bottom, use '6'). This creates a '3D' depth effect."
