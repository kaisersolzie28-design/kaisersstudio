import os
import logging
from pathlib import Path
from typing import Dict, Any, Tuple
from PIL import Image, ImageDraw, ImageFont

# Import robustly configured MoviePy
try:
    from moviepy.editor import ImageClip
except ImportError:
    try:
        from moviepy import ImageClip
    except ImportError:
        try:
            from moviepy.video.VideoClip import ImageClip
        except ImportError:
            ImageClip = None

from modules.m1_breakdown import Shot
from modules.pipeline_utils import get_proxy_path, get_full_res_path, ensure_storage_dirs, PROJECT_ROOT

logger = logging.getLogger("StoryboardStudio.Factory")

def get_text_width_and_height(text: str, font: ImageFont.ImageFont) -> Tuple[int, int]:
    """Helper to calculate text dimensions compatibility layer for Pillow versions."""
    try:
        bbox = font.getbbox(text)
        return bbox[2] - bbox[0], bbox[3] - bbox[1]
    except Exception:
        # Fallback for very old PIL versions or basic fonts
        return len(text) * 12, 24

def wrap_text(text: str, max_width: int, font: ImageFont.ImageFont) -> list:
    """Wraps text to fit a specific width in pixels."""
    words = text.split(" ")
    lines = []
    current_line = []
    
    for word in words:
        current_line.append(word)
        line_str = " ".join(current_line)
        w, _ = get_text_width_and_height(line_str, font)
        if w > max_width:
            if len(current_line) > 1:
                current_line.pop()
                lines.append(" ".join(current_line))
                current_line = [word]
            else:
                lines.append(line_str)
                current_line = []
                
    if current_line:
        lines.append(" ".join(current_line))
    return lines

def generate_storyboard_card(shot: Shot, project_title: str, width: int = 1920, height: int = 1080) -> Image.Image:
    """
    Draws a visually appealing, premium storyboard card with a dark Tokyo-night theme,
    color-coded borders, and metadata overlays.
    """
    # Base dark theme background
    background_color = "#12131C"  # Deep slate-black
    card_bg = "#1A1B26"           # Dark container
    text_color = "#C0CAF5"        # Ice blue text
    accent_color = "#7AA2F7"      # Blue accent
    
    # Border theme based on shot type
    shot_type_lower = shot.shot_type.lower()
    if "close" in shot_type_lower:
        border_color = "#F7768E"  # Vibrant Coral/Red
    elif "medium" in shot_type_lower:
        border_color = "#BB9AF3"  # Electric Purple
    elif "wide" in shot_type_lower:
        border_color = "#7AA2F7"  # Tokyo Blue
    elif "pov" in shot_type_lower:
        border_color = "#E0AF68"  # Warm Amber
    else:
        border_color = "#9ECE6A"  # Mint Green
        
    img = Image.new("RGB", (width, height), color=background_color)
    draw = ImageDraw.Draw(img)
    
    # Draw a stylized card background with rounded inner border effect
    draw.rectangle([30, 30, width - 30, height - 30], fill=card_bg, outline=border_color, width=6)
    
    # Load fonts dynamically with fallbacks
    font_title = font_subtitle = font_body = font_footer = None
    font_paths = [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                font_title = ImageFont.truetype(fp, 56)
                font_subtitle = ImageFont.truetype(fp, 36)
                font_body = ImageFont.truetype(fp, 30)
                font_footer = ImageFont.truetype(fp, 24)
                break
            except Exception:
                continue
                
    if not font_title:
        font_title = font_subtitle = font_body = font_footer = ImageFont.load_default()
        
    # Title & Header
    draw.text((70, 60), f"PROJECT: {project_title.upper()}", fill="#565F89", font=font_subtitle)
    draw.text((70, 110), f"SHOT {shot.shot_id} • {shot.shot_type.upper()}", fill=border_color, font=font_title)
    
    # Divider line
    draw.line([70, 190, width - 70, 190], fill="#3b4261", width=3)
    
    # Visual Description Box
    max_text_width = width - 200
    wrapped_desc_lines = wrap_text(shot.description, max_text_width, font_body)
    
    # Draw centered visual description
    y_start = height // 3 + 20
    line_spacing = 48
    for i, line in enumerate(wrapped_desc_lines):
        line_w, _ = get_text_width_and_height(line, font_body)
        x = (width - line_w) // 2
        draw.text((x, y_start + i * line_spacing), line, fill="#F7F8FC", font=font_body)
        
    # Dialogue Box (if exists)
    if shot.dialogue:
        y_dialogue = y_start + len(wrapped_desc_lines) * line_spacing + 60
        dialogue_text = f'"{shot.dialogue}"'
        wrapped_diag_lines = wrap_text(dialogue_text, max_text_width - 100, font_body)
        
        # Dialogue box background highlight
        for j, d_line in enumerate(wrapped_diag_lines):
            line_w, line_h = get_text_width_and_height(d_line, font_body)
            dx = (width - line_w) // 2
            # subtle glow background
            draw.rectangle([dx - 15, y_dialogue + j * line_spacing - 5, dx + line_w + 15, y_dialogue + j * line_spacing + line_h + 5], fill="#1F2335")
            draw.text((dx, y_dialogue + j * line_spacing), d_line, fill="#E0AF68", font=font_body)
            
    # Metadata Footer (Camera, Audio, Duration)
    y_footer = height - 120
    draw.line([70, y_footer - 20, width - 70, y_footer - 20], fill="#3b4261", width=2)
    
    movement_str = f"CAMERA MOVEMENT: {shot.camera_movement or 'Static'}"
    audio_str = f"AUDIO: {shot.audio_cue or 'Silence'}"
    duration_str = f"DURATION: {shot.duration:.2f}s"
    
    draw.text((70, y_footer), movement_str, fill="#9ECE6A", font=font_footer)
    draw.text((width // 3 + 20, y_footer), audio_str, fill="#2AC3DE", font=font_footer)
    draw.text((2 * width // 3 + 40, y_footer), duration_str, fill="#BB9AF3", font=font_footer)
    
    return img

def render_shot_clip(shot: Shot, project_title: str) -> Dict[str, Any]:
    """
    Renders both proxy and full-res video files for a given shot.
    Returns status info including the file paths.
    """
    ensure_storage_dirs()
    
    proxy_path = get_proxy_path(shot.shot_id)
    full_path = get_full_res_path(shot.shot_id)
    
    # 1. Generate full-res image card (1920x1080)
    full_img = generate_storyboard_card(shot, project_title, width=1920, height=1080)
    temp_dir = PROJECT_ROOT / "storage" / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    temp_full_img_path = temp_dir / f"temp_shot_{shot.shot_id}_full.png"
    full_img.save(temp_full_img_path)
    
    # 2. Generate proxy image card (640x360)
    proxy_img = full_img.resize((640, 360), Image.Resampling.LANCZOS)
    temp_proxy_img_path = temp_dir / f"temp_shot_{shot.shot_id}_proxy.png"
    proxy_img.save(temp_proxy_img_path)
    
    result = {
        "shot_id": shot.shot_id,
        "proxy_status": "failed",
        "full_res_status": "failed",
        "proxy_path": str(proxy_path),
        "full_res_path": str(full_path)
    }
    
    if ImageClip is None:
        logger.error("MoviePy is not installed; skipping video file creation.")
        return result
        
    try:
        # Compile full resolution shot clip
        logger.info(f"Rendering full-res shot {shot.shot_id} ({shot.duration}s)...")
        clip = ImageClip(str(temp_full_img_path))
        if hasattr(clip, "with_duration"):
            clip = clip.with_duration(shot.duration)
        else:
            clip = clip.set_duration(shot.duration)
            
        clip.write_videofile(
            str(full_path),
            fps=24,
            codec="libx264",
            audio=False,
            logger=None  # Suppress moviepy verbose output
        )
        clip.close()
        result["full_res_status"] = "success"
        
        # Compile low-resolution proxy shot clip
        logger.info(f"Rendering low-res proxy shot {shot.shot_id} ({shot.duration}s)...")
        proxy_clip = ImageClip(str(temp_proxy_img_path))
        if hasattr(proxy_clip, "with_duration"):
            proxy_clip = proxy_clip.with_duration(shot.duration)
        else:
            proxy_clip = proxy_clip.set_duration(shot.duration)
            
        proxy_clip.write_videofile(
            str(proxy_path),
            fps=10,
            codec="libx264",
            audio=False,
            logger=None
        )
        proxy_clip.close()
        result["proxy_status"] = "success"
        
    except Exception as e:
        logger.error(f"Error compiling video files for shot {shot.shot_id}: {e}")
    finally:
        # Clean up temporary images
        if temp_full_img_path.exists():
            temp_full_img_path.unlink()
        if temp_proxy_img_path.exists():
            temp_proxy_img_path.unlink()
            
    return result

def compile_shots_factory(shot_list: list, project_title: str) -> Dict[str, Any]:
    """
    Iterate over the shot list, compile clips for each shot, and handle failure gracefully
    so that one failed shot does not abort the entire pipeline.
    """
    logger.info(f"Starting production factory for '{project_title}' with {len(shot_list)} shots...")
    results = {}
    
    for shot in shot_list:
        try:
            shot_result = render_shot_clip(shot, project_title)
            results[shot.shot_id] = shot_result
        except Exception as e:
            logger.error(f"Critical failure on shot {shot.shot_id} generation: {e}")
            results[shot.shot_id] = {
                "shot_id": shot.shot_id,
                "proxy_status": "failed",
                "full_res_status": "failed",
                "error": str(e)
            }
            
    success_count = sum(1 for r in results.values() if r.get("full_res_status") == "success")
    logger.info(f"Factory production complete: {success_count}/{len(shot_list)} full-res shots created successfully.")
    return results
