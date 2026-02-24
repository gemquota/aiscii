# AISCII: ULMVS - Ultimate Layered Maximum Viable Stack

## Project Overview
AISCII is a cutting-edge web application that converts YouTube videos into high-performance 24-bit RGB 3D ASCII cinematic animations. It utilizes a 5-layer mathematical pipeline (NumPy/OpenCV) to extract structure, smooth gradients, trace vector edges, simulate optical flow, and map perceptual color. The system uses a pre-rendering rasterization paradigm, outputting an `.mp4` video file for smooth frontend playback.

## System Architecture
*   **Backend:** FastAPI (Python 3.10+) with async endpoints and WebSockets for real-time telemetry.
*   **Task Queue:** Redis (Broker) and Celery (Worker pool).
*   **Media Pipeline:** `yt-dlp` for ingestion, `FFmpeg` for encoding, `NumPy/OpenCV` for frame processing.
*   **Frontend:** SvelteKit (Svelte 4) with Tailwind CSS and native transitions.

## Directory Structure
*   `backend/`: FastAPI server, Celery worker, and ULMVS mathematical engine.
*   `frontend/`: SvelteKit SPA.
*   `version/`: Formal version tracking and changelog system.
*   `logs/`: Centralized log output for all services.
*   `run_ulmvs.sh`: Single-command launcher for the full stack.
*   `stop_ulmvs.sh`: Cleanup script to stop all services.

## Versioning & Changelog Protocol
Every change made to this project MUST be documented according to the protocol in `version/protocol.md`.
*   **Increment:** Every set of changes increments the version (e.g., `0.1.01` -> `0.1.02`).
*   **Files:** Individual logs in `version/changelog/NNNNN.md` aggregated into `version/changelog.md`.
*   **Update:** Current state is always reflected in `version/version.md`.

## Building and Running
1. Ensure Redis is running (`sudo service redis-server start`).
2. Run `./run_ulmvs.sh` to start the backend, worker, and frontend.
3. Access the UI at `http://localhost:5173`.
4. Monitor logs in `logs/` (e.g., `tail -f logs/celery.log`).
