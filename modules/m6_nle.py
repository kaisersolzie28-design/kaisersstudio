import logging
from pathlib import Path
from typing import List, Dict, Any

# Import robustly configured MoviePy
try:
    from moviepy.editor import VideoFileClip, concatenate_videoclips
except ImportError:
    try:
        from moviepy import VideoFileClip, concatenate_videoclips
    except ImportError:
        try:
            from moviepy.video.io.VideoFileClip import VideoFileClip
            from moviepy.video.compositing.concatenate import concatenate_videoclips
        except ImportError:
            VideoFileClip = None
            concatenate_videoclips = None

from modules.m1_breakdown import Shot
from modules.pipeline_utils import get_proxy_path, get_full_res_path, has_proxy, PROJECT_ROOT

logger = logging.getLogger("StoryboardStudio.NLE")

def compile_production(shot_list: List[Shot], output_name: str, use_proxies: bool = True) -> Dict[str, Any]:
    """
    Compiles the final production timeline by concatenating individual shot video clips.
    Implements a Proxy-First logic.
    """
    output_dir = PROJECT_ROOT / "storage"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = output_dir / f"{output_name}.mp4"
    result = {
        "output_path": str(output_path),
        "status": "failed",
        "mode_used": "none",
        "error": None
    }
    
    if VideoFileClip is None or concatenate_videoclips is None:
        err_msg = "MoviePy is not installed; skipping compilation."
        logger.error(err_msg)
        result["error"] = err_msg
        return result
        
    if not shot_list:
        err_msg = "Shot list is empty; nothing to compile."
        logger.error(err_msg)
        result["error"] = err_msg
        return result

    # 1. Determine compilation mode (Proxy-First Verification)
    mode = "proxy" if use_proxies else "full_res"
    logger.info(f"Initiating NLE compile. Target mode: {mode}")
    
    if mode == "proxy":
        # Verify that EVERY shot has an available proxy
        all_proxies_present = True
        for shot in shot_list:
            if not has_proxy(shot.shot_id):
                logger.warning(f"Missing proxy file for shot {shot.shot_id}!")
                all_proxies_present = False
                break
                
        if not all_proxies_present:
            logger.info("Falling back to full-resolution compilation due to missing proxy file(s).")
            mode = "full_res"
            
    # 2. Gather clip paths
    clip_paths = []
    for shot in shot_list:
        if mode == "proxy":
            clip_path = get_proxy_path(shot.shot_id)
        else:
            clip_path = get_full_res_path(shot.shot_id)
            
        if not clip_path.exists():
            err_msg = f"Required clip file not found: {clip_path}"
            logger.error(err_msg)
            result["error"] = err_msg
            return result
            
        clip_paths.append(clip_path)
        
    # 3. Load and concatenate clips
    clips = []
    try:
        logger.info(f"Loading {len(clip_paths)} clips for concatenation...")
        for path in clip_paths:
            clips.append(VideoFileClip(str(path)))
            
        logger.info("Concatenating video clips...")
        final_clip = concatenate_videoclips(clips, method="compose")
        
        # Determine output render settings
        fps = 10 if mode == "proxy" else 24
        logger.info(f"Rendering compiled timeline to {output_path} (fps={fps})...")
        
        final_clip.write_videofile(
            str(output_path),
            fps=fps,
            codec="libx264",
            audio=False,
            logger=None
        )
        
        # Close clips to free file handles (especially on macOS/Windows)
        final_clip.close()
        for c in clips:
            c.close()
            
        logger.info("NLE Compilation finished successfully.")
        result["status"] = "success"
        result["mode_used"] = mode
        
    except Exception as e:
        logger.error(f"Error compiling timeline: {e}")
        result["error"] = str(e)
    
    return result
