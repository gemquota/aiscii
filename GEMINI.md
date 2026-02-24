# AISCII: 3D Structural YouTube-to-ASCII Cinema

## Project Overview
AISCII is a specialized web application that converts YouTube videos into stylized ASCII animations. Unlike traditional ASCII converters that map brightness directly to characters, AISCII uses a "3D structural" mapping algorithm. This algorithm analyzes 2x2 pixel blocks to determine density and mass "bias" (top, bottom, left, right), mapping these to characters that represent the structural shape of the image (e.g., `^`, `_`, `9`, `6`).

The project also serves as a laboratory for **Prompt-to-Code Derivatives**, where the original application was reconstructed using three distinct prompt styles (Technical, Feature-Driven, and Creative).

### Main Technologies
- **Backend:** Python (Flask), `yt-dlp` (Video download), `FFmpeg` (Frame and audio extraction), `Pillow` & `NumPy` (Image analysis).
- **Frontend:** Vanilla JavaScript, HTML5, CSS3. Uses `requestAnimationFrame` to synchronize ASCII frames with the extracted audio track.
- **Data Streaming:** Uses `application/x-ndjson` to stream real-time progress from the backend to the frontend.

## Directory Structure
- `app.py`: Original backend implementation.
- `index.html`: Original frontend implementation.
- `prompts/`: Contains the prompt variations (`ga.md`, `gb.md`, `gc.md`) and the combined `g3.md`.
- `deriv/`: Contains derivative implementations generated from the prompts.
  - `ga/`, `gb/`, `gc/`: Individual implementations for each prompt style.
  - `g3/`: A portal and orchestrator that manages the derivative versions.
- `static/`: (Generated at runtime) Stores extracted audio and video frames.

## Building and Running

### Prerequisites
- Python 3.9+
- FFmpeg installed and in the system PATH.
- `yt-dlp` installed (`pip install yt-dlp`).
- Python libraries: `pip install flask pillow numpy`.

### Running the Application
- **Standard Run:** `python app.py` (Server starts on `localhost:5000`).
- **Derivative Portal:** `python deriv/g3/app.py` (Server starts on `localhost:5003`). 
  - *Note: Running the G3 app will automatically attempt to launch the sub-servers for GA, GB, and GC on ports 5000, 5001, and 5002 respectively.*

## Development Conventions
- **Asynchronous Processing:** Long-running video processing tasks are handled via streaming responses to provide real-time UI feedback.
- **Stateless Conversions:** The application cleans up the `static/` directory and temporary files before each new conversion to ensure no carry-over between requests.
- **Structural Mapping:** Always prioritize the "structural mass" analysis logic when modifying the ASCII conversion algorithm.
