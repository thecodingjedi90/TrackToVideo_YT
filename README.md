# TrackToVideo_YT

A Python script that processes audio files from a given directory, combines them into a single YouTube video, and adds a static image as a visual element with an auto-generated tracklist overlay.

## Features

- Scans a folder for audio tracks (e.g., `.aiff`, `.wav`).
- Reads track metadata mappings and global properties (Artist, Year, Title) from a `metadata.txt` file.
- Generates a preview image containing the cover art overlaid with the tracklist and timestamps.
- Concatenates the audio and encodes a final `.mp4` video optimized for YouTube using FFmpeg.
- Keeps your workspace clean by organizing all generated logs and outputs into a `metadata_logs` directory.

## Future Enhancements
- **Web UI:** Make the generation process accessible via a Streamlit UI.
- **Format Support:** Add support for a wider array of input and output audio/video conversion formats.

## Example Usage

1. **Setup Directory:** Place your audio files next to the script in your project folder.
2. **Artwork:** Add a cover image (e.g., `cover.png` or `album_art.png`) in the root folder or inside `metadata_logs/`.
3. **Metadata:** Create or use the example `metadata.txt` (inside `metadata_logs/`) to map audio filenames to their desired track titles in the video.
4. **Run:** Execute the generation script:
   ```bash
   python metadata_logs/generate_video.py .
   ```

## Requirements
- `Python 3.x`
- `Pillow` (PIL) for image processing (`pip install Pillow`)
- `ffmpeg` installed and available in your system's PATH
