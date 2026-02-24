# AISCII Project Changelog

## Table of Contents
*   [0.2.01 - Functional Cleanup & UI Normalization](#version-0201---functional-cleanup--ui-normalization)
*   [0.2.00 - The Comparative Workbench & Local Ingress](#version-0200---the-comparative-workbench--local-ingress)
*   [0.1.01 - ULMVS Baseline](#version-0101---ulmvs-baseline)

---

# Version 0.2.01 - Functional Cleanup & UI Normalization

## Summary
Resolved integration issues between the frontend and backend by aligning parameter naming conventions. Removed themed nomenclature in favor of standard functional terms and simplified the UI layout for better reliability.

## Changes

### Backend (`backend/main.py`)
*   **API Normalization:** Refactored endpoints to return JSON-wrapped error messages rather than raising exceptions, ensuring consistent frontend handling.
*   **Path Correction:** Refined absolute path resolution for `venv` binaries to ensure cross-directory reliability.

### Frontend (`frontend/src/routes/+page.svelte`)
*   **Parameter Alignment:** Switched request bodies to use snake_case (`font_scale`, `edge_threshold`, etc.) to match the backend's Pydantic models, resolving 422 errors.
*   **Vocabulary Normalization:** Removed all "Space/Satellite" themed text. Replaced with functional terms: "Uplinking" -> "Starting", "Satellite" -> "Core", "Compute Cinematic" -> "Start".
*   **UI Simplification:** Refined the telemetry view and player controls for a more professional, "pro-tool" aesthetic.
*   **Bug Fixes:** Fixed a potential race condition in the master clock synchronization.

## Technical Improvements
*   **Robustness:** Added defensive try/catch blocks around localStorage and API fetches.
*   **Sync Logic:** Improved the `videoElements` array management to prevent `undefined` references during dynamic grid updates.

---

# Version 0.2.00 - The Comparative Workbench & Local Ingress

## Summary
A major version increment introducing a sophisticated "Workbench" workflow. This allows users to tweak parameters in real-time using a single-frame preview, manage a library of presets, and compare multiple full-motion renders in a synchronized dynamic grid.

## New Features

### Backend (`backend/`)
*   **Preview Endpoint (`/api/preview`):** New fast-path endpoint that rasterizes a single frame at a specific timestamp. Used for the "Live Draft" view.
*   **Frame Backup System:** Automatically saves every original extracted frame to `backups/<video_title>/frames/` for future reference or re-processing.
*   **Local Ingress:** Support for processing local directories of frames instead of strictly requiring a YouTube URL.
*   **Enhanced Engine (`ulmvs_engine.py`):**
    *   **Preprocessing:** Added `contrast` (alpha) and `saturation` adjustments.
    *   **Dithering:** Added `dither_mode` support (Ordered Bayer vs. Diffusion).
    *   **Task Isolation:** Renders are now saved with unique UUID filenames (`output_{uuid}.mp4`).
*   **API (`main.py`):** Added `/api/backups` to list available frame sets.

### Frontend (`frontend/`)
*   **Default Video:** Set to `https://www.youtube.com/watch?v=TuJqUvBj4rE` as the system baseline.
*   **Source Toggle:** Switch between YouTube downloads and Local Folder processing.
*   **Backup Navigator:** Quickly select previously processed frame sets from the UI.
*   **The Workbench:**
    *   **Split View:** Dedicated "Reference" vs "Draft" comparison area.
    *   **Live Tuning:** Sliders now trigger a debounced preview request, updating the "Draft" image instantly in the sidebar.
    *   **New Sliders:** Added controls for `Contrast` and `Saturation`.
    *   **Action Bar:** `Apply` (Render), `Save Preset`, `Load Preset`, `Reset`.
*   **Gallery Grid:**
    *   **Dynamic Layout:** Automatically adjusts columns/rows based on the number of completed renders.
*   **Master Transport:** A global synchronization engine that ensures all video players seek and play in perfect unison.

---

# Version 0.1.01 - ULMVS Baseline

## Project Scope
This version represents the baseline "Ultimate Layered Maximum Viable Stack" (ULMVS) after moving it to the project root and removing legacy experiment files.

## Core Components
*   **Backend (`backend/`):**
    *   `main.py`: FastAPI server handling video ingestion and task orchestration.
    *   `worker.py`: Celery worker for processing asynchronous video conversion tasks.
    *   `ulmvs_engine.py`: 5-layer ASCII rasterization engine (NumPy/OpenCV/Pillow).
    *   `requirements.txt`: Backend dependency list.
*   **Frontend (`frontend/`):**
    *   SvelteKit project with Tailwind CSS.
    *   `src/routes/+page.svelte`: Main SPA interface with Input, Telemetry, and Playback states.
    *   `src/routes/+layout.svelte`: Global layout and style injection.
*   **Infrastructure:**
    *   `run_ulmvs.sh`: Bash script to start Redis, Celery, FastAPI, and Vite.
    *   `stop_ulmvs.sh`: Bash script to stop the stack.
    *   `ULMVS_README.md`: Technical documentation.
*   **Tracking:**
    *   `version/`: Initialized version tracking and protocol.
