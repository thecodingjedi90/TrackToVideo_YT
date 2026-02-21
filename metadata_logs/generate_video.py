import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

def get_duration(file_path):
    """Calculates audio duration for timestamping and video length."""
    try:
        cmd = ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
               '-of', 'default=noprint_wrappers=1:nokey=1', file_path]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return float(result.stdout.strip())
    except:
        return 0.0

def format_timestamp(seconds):
    """Formats seconds into YouTube-friendly chapter markers."""
    mins, secs = divmod(int(seconds), 60)
    hours, mins = divmod(mins, 60)
    return f"{hours:02d}:{mins:02d}:{secs:02d}" if hours > 0 else f"{mins:02d}:{secs:02d}"

def process_folder(folder_path):
    audio_ext = ".aiff"
    image_names = ["cover.png", "album_art.png", "folder.jpg", "art.jpg"]
    
    folder_path = os.path.abspath(folder_path)
    folder_name = os.path.basename(folder_path)
    metadata_logs_dir = os.path.join(folder_path, 'metadata_logs')
    
    if not os.path.exists(metadata_logs_dir): 
        os.makedirs(metadata_logs_dir)

    tracks = sorted([f for f in os.listdir(folder_path) if f.endswith(audio_ext)])
    
    # Search for artwork in metadata_logs first, then fallback to folder_path
    art_file_path = None
    for search_dir in [metadata_logs_dir, folder_path]:
        art_file = next((f for f in os.listdir(search_dir) if f.lower() in image_names), None)
        if art_file:
            art_file_path = os.path.join(search_dir, art_file)
            break

    if not tracks:
        print(f"No {audio_ext} tracks found in: {folder_path}")
        return
        
    if not art_file_path:
        print(f"No artwork image found. Please add one of the following to the folder or metadata_logs: {', '.join(image_names)}")
        return

    # Parse metadata.txt mapping
    metadata_file = os.path.join(metadata_logs_dir, "metadata.txt")
    if not os.path.exists(metadata_file):
        metadata_file = os.path.join(folder_path, "metadata.txt")
    track_mapping = {}
    global_props = {}
    
    if not os.path.exists(metadata_file):
        print(f"Error: metadata.txt not found in {folder_path}. Please create one with mappings like 'Track_01==Name String 1'.")
        return
        
    with open(metadata_file, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith('#'): continue
            
            parts = line.split("==")
            if len(parts) >= 2:
                key = parts[0].strip()
                value = parts[1].strip()
                
                # Global properties
                if key in ["TRACK_TITLE", "VIDEO_DESCRIPTION", "ARTIST_NAME", "CUSTOM_FONT", "WATERMARK", "YEAR_OF_RECORDING"]:
                    global_props[key] = value
                else:
                    # Strip extensions if the user provided them, to make mapping robust
                    clean_key = os.path.splitext(key)[0]
                    track_mapping[clean_key] = value
            else:
                print(f"Warning: Line {line_num} in metadata.txt is not formatted correctly: '{line}'")

    # Override defaults with global props if present
    artist_name = global_props.get("ARTIST_NAME", "Pijush Kanti Sarkar")
    video_title = global_props.get("TRACK_TITLE", f"{artist_name} — {folder_name}")
    video_desc = global_props.get("VIDEO_DESCRIPTION", "Posthumous archival release for preservation purposes.")
    custom_font = global_props.get("CUSTOM_FONT", None)

    # Validate that all audio tracks have a mapping
    missing_mappings = []
    for track in tracks:
        track_base = os.path.splitext(track)[0]
        if track_base not in track_mapping:
            missing_mappings.append(track_base)
            
    if missing_mappings:
        print("Error: The following audio tracks are missing mappings in metadata.txt:")
        for missing in missing_mappings:
            print(f"  - {missing}")
        print("Please add these mappings and run the script again.")
        return

    output_video = os.path.join(metadata_logs_dir, f"{folder_name}.mp4")
    
    tracklist_str = ""
    current_time = 0.0
    list_file_path = os.path.join(metadata_logs_dir, "ffmpeg_list.txt")
    
    # Build the concat list and calculate total audio length
    track_info = []
    with open(list_file_path, "w") as f_list:
        for track in tracks:
            track_path = os.path.join(folder_path, track)
            formatted_time = format_timestamp(current_time)
            
            # Use mapped name instead of filename
            track_base = os.path.splitext(track)[0]
            track_name = track_mapping[track_base]
            
            tracklist_str += f"{formatted_time} {track_name}\n"
            track_info.append(f"{formatted_time} - {track_name}")
            
            current_time += get_duration(track_path)
            escaped_track = track_path.replace("'", "'\\''")
            f_list.write(f"file '{escaped_track}'\n")

    # Generate Image with Tracklist
    print(f"Generating preview image with tracklist...")
    try:
        base_img = Image.open(art_file_path).convert("RGBA")
        
        # Create a drawing context
        draw = ImageDraw.Draw(base_img)
        
        # Try to load custom font, or handle Bengali characters
        try:
            custom_font_path = None
            if custom_font:
                if os.path.exists(os.path.join(metadata_logs_dir, custom_font)):
                    custom_font_path = os.path.join(metadata_logs_dir, custom_font)
                elif os.path.exists(os.path.join(folder_path, custom_font)):
                    custom_font_path = os.path.join(folder_path, custom_font)
                    
            if custom_font_path:
                font = ImageFont.truetype(custom_font_path, 30)
            else:
                # Check if we need a font with broader language support (like Bengali)
                # by doing a very rough non-ASCII check on the track titles.
                needs_complex_font = any(ord(c) > 127 for info in track_info for c in info)
                
                if needs_complex_font:
                    try:
                        font = ImageFont.truetype("/System/Library/Fonts/KohinoorBangla.ttc", 30)
                    except IOError:
                        # Fallback to Arial if macOS Bangla font is missing
                        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 30)
                else:
                    try:
                        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 30)
                    except IOError:
                        font = ImageFont.load_default()
        except Exception:
            font = ImageFont.load_default()

        # Add a subtle semi-transparent dark overlay for text readability
        overlay = Image.new('RGBA', base_img.size, (0, 0, 0, 160))
        base_img = Image.alpha_composite(base_img, overlay)
        draw = ImageDraw.Draw(base_img)

        # Draw the title
        draw.text((50, 50), video_title, font=font, fill=(255, 255, 255, 255))
        
        # Draw underline for title
        title_bbox = draw.textbbox((50, 50), video_title, font=font)
        # title_bbox is (left, top, right, bottom)
        line_y = title_bbox[3] + 8 # 8 pixels below the text
        draw.line([(title_bbox[0], line_y), (title_bbox[2], line_y)], fill=(255, 255, 255, 255), width=3)
        
        # Draw the tracks
        y_position = 120
        for info in track_info:
            draw.text((50, y_position), info, font=font, fill=(200, 200, 200, 255))
            y_position += 40 # Line spacing
            
            # Prevent text from going off screen
            if y_position > base_img.height - 50:
                draw.text((50, y_position), "...and more", font=font, fill=(200, 200, 200, 255))
                break
                
        # Draw the watermark at the bottom right if provided
        watermark_text = global_props.get("WATERMARK")
        if watermark_text:
            text_bbox = draw.textbbox((0, 0), watermark_text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            
            x_position = base_img.width - text_width - 30 # 30px padding from right
            y_position = base_img.height - text_height - 30 # 30px padding from bottom
            
            draw.text((x_position, y_position), watermark_text, font=font, fill=(150, 150, 150, 255))  # slightly dimmer white
            
        # Draw Artist Name and Year of Recording at the top right
        artist_name = global_props.get("ARTIST_NAME", "")
        year_of_recording = global_props.get("YEAR_OF_RECORDING", "")
        
        # We start drawing from the top, keeping a 50px padding from the top edge
        top_y_position = 50
        
        if artist_name:
            artist_bbox = draw.textbbox((0, 0), artist_name, font=font)
            artist_width = artist_bbox[2] - artist_bbox[0]
            artist_height = artist_bbox[3] - artist_bbox[1]
            x_pos = base_img.width - artist_width - 50 # 50px padding from right edge
            draw.text((x_pos, top_y_position), artist_name, font=font, fill=(200, 200, 200, 255))
            top_y_position += artist_height + 10 # Move down for the next line
            
        if year_of_recording:
            year_bbox = draw.textbbox((0, 0), year_of_recording, font=font)
            year_width = year_bbox[2] - year_bbox[0]
            x_pos = base_img.width - year_width - 50
            draw.text((x_pos, top_y_position), year_of_recording, font=font, fill=(200, 200, 200, 255))

            
        # Save temporary image
        preview_image_path = os.path.join(metadata_logs_dir, "preview_cover.png")
        base_img.convert("RGB").save(preview_image_path)
        print(f"\nPreview image saved to: {preview_image_path}")
        
    except Exception as e:
        print(f"Error generating image: {e}")
        return

    # Wait for user confirmation
    user_input = input("\nPlease check the preview image. Do you want to proceed with this image? (y/n): ")
    if user_input.lower() != 'y':
        print("Operation cancelled. You can modify the script or image and run again.")
        os.remove(list_file_path)
        return

    # Create metadata file with legal protections and tracklist
    desc_filename = os.path.join(metadata_logs_dir, f"{folder_name}_Description.txt")
    with open(desc_filename, "w", encoding="utf-8") as f_desc:
        f_desc.write(f"TITLE: {video_title}\n\nTRACKLIST:\n{tracklist_str}\n")
        f_desc.write("-" * 40 + f"\n© 2026 The Estate of {artist_name}.\n")
        f_desc.write(video_desc + "\n")

    # --- FFMPEG EXECUTION ---
    # Note: We add 10 seconds to the image loop (-t current_time + 10) 
    # to create a silent tail for the YouTube End Screen elements.
    print(f"\nStarting video render: {video_title}")
    
    ffmpeg_cmd = [
        'ffmpeg', '-y',
        '-f', 'concat', '-safe', '0', '-i', list_file_path, # Audio Input
        '-loop', '1', '-t', str(current_time + 10), '-i', preview_image_path, # Video Input
        '-c:v', 'libx264', '-tune', 'stillimage',
        '-c:a', 'aac', '-b:a', '320k',
        '-pix_fmt', 'yuv420p',
        '-af', f'afade=t=out:st={current_time-3}:d=3', # 3-second audio fade out
        output_video
    ]
    
    # Track the start times of each track so we can map FFmpeg's time to the track name
    track_start_times = []
    c_time = 0.0
    for track in tracks:
        # Get mapped track name
        track_base = os.path.splitext(track)[0]
        track_name = track_mapping[track_base]
        
        track_start_times.append({
            "name": track_name,
            "start": c_time
        })
        track_path = os.path.join(folder_path, track)
        c_time += get_duration(track_path)
    
    import re
    # We use universal_newlines=True and capture stderr, which FFmpeg uses for progess logs
    process = subprocess.Popen(
        ffmpeg_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True
    )

    current_track_idx = -1
    for line in process.stdout:
        # FFmpeg prints progress lines like: 
        # frame=   46 fps= 11 q=28.0 size=       0KiB time=00:00:01.32 bitrate=   0.3kbits/s speed=0.312x
        if "time=" in line:
            time_match = re.search(r"time=(\d{2}):(\d{2}):(\d{2}\.\d{2})", line)
            if time_match:
                hours, minutes, seconds = map(float, time_match.groups())
                current_ffmpeg_seconds = (hours * 3600) + (minutes * 60) + seconds
                
                # Find which track this time corresponds to
                new_idx = 0
                for i, track_data in enumerate(track_start_times):
                    if current_ffmpeg_seconds >= track_data["start"]:
                        new_idx = i
                
                # If we've crossed into a new track, print a debug message
                if new_idx != current_track_idx:
                    current_track_idx = new_idx
                    print(f"- [FFmpeg] Merging Track {current_track_idx + 1}/{len(tracks)}: {track_start_times[current_track_idx]['name']}")

    process.wait()
    if process.returncode == 0:
        print(f"\nRender Complete! Output saved to: {output_video}")
    else:
        print("\nFFmpeg encountered an error.")
        
    try:
        os.remove(list_file_path)
        os.remove(preview_image_path)
    except OSError:
        pass

if __name__ == "__main__":
    # By default, process the current working directory.
    # You can change '.' to any specific folder path.
    process_folder('.')
