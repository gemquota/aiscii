# AISCII Versioning & Changelog Protocol

## Role and Objective
Every update, removal, addition, or change must be rigorously documented using the following version tracking system.

## Versioning Scheme
*   **Format:** `0.1.XX` (e.g., `0.1.01`, `0.1.02`).
*   **Increment:** Every set of requested changes increments the version by `0.0.01`.

## File Structure
1.  **`version/version.md`**: Keeps track of the current version and all changes made in the *last* update.
2.  **`version/changelog/`**: Subdirectory containing individual markdown files for each version.
    *   **Naming:** `NNNNN.md` (e.g., `00101.md`, `00102.md`).
3.  **`version/changelog.md`**: A master file containing:
    *   A Table of Contents linking to each entry.
    *   The concatenated content of all files in `version/changelog/` with clear separators (`---` or `###`).

## Initial State (Version 0.1.01)
The initial version `0.1.01` documents the "ULMVS" (Ultimate Layered Maximum Viable Stack) components after the project refactor to root.

## Instructions for the Agent
1.  Before implementing any requested changes, identify the next version number.
2.  After implementation, update `version/version.md`.
3.  Create the new `version/changelog/NNNNN.md` file detailing the changes.
4.  Re-generate `version/changelog.md` to include the new entry and update the TOC.
