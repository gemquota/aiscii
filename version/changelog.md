# AISCII Project Changelog

## Table of Contents
*   [0.1.01 - ULMVS Baseline](#version-0101---ulmvs-baseline)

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
