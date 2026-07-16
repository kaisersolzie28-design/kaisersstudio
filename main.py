import os
import sys
import logging
from pathlib import Path

from modules.pipeline_utils import ensure_storage_dirs, PROJECT_ROOT
from modules.m1_breakdown import breakdown_script
from modules.m4_factory import compile_shots_factory
from modules.m5_asva import analyze_audio_sync
from modules.m6_nle import compile_production

# Setup logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("StoryboardStudio.Main")

# Premium CLI display constants
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
MAGENTA = "\033[95m"
BOLD = "\033[1m"
RESET = "\033[0m"

DEMO_SCRIPT = """[THE NEON SYNAPSE]
A sci-fi synth-pop music video concept.

SHOT 1: Wide Shot. 
A lone cyberpunk artist stands on a rooftop overlooking a rain-slicked futuristic skyline illuminated by purple and teal holograms.
Duration: 5.0
Camera: Slow push in on the artist.
Audio: Low synth hum with rain sound effects.

SHOT 2: Medium Shot.
The artist puts on glowing LED visor glasses reflecting neon signboards.
Duration: 3.5
Camera: Static.
Audio: Synthesis beat starts to kick in.

SHOT 3: Close-up.
The artist's fingers tap a glowing holographic synthesizer keyboard.
Duration: 4.2
Dialogue: "Reality is just signal processing."
Camera: Tracking movement following the hands.
Audio: Full synth melody peaks.

SHOT 4: POV Shot.
Looking through the artist's glowing visor as neon data feeds, beat grids, and waveform analysis overlay the digital city.
Duration: 5.5
Camera: Pan left to right.
Audio: Heavy drums layer with ambient synth pad.
"""

def print_header(title: str):
    print(f"\n{BOLD}{CYAN}{'=' * 60}{RESET}")
    print(f"{BOLD}{MAGENTA}   {title}{RESET}")
    print(f"{BOLD}{CYAN}{'=' * 60}{RESET}\n")

def print_footer():
    print(f"\n{BOLD}{CYAN}{'=' * 60}{RESET}")
    print(f"{BOLD}{GREEN}   PIPELINE PROCESS COMPLETED SUCCESSFULLY{RESET}")
    print(f"{BOLD}{CYAN}{'=' * 60}{RESET}\n")

def run_pipeline(script_text: str, project_title: str = "Neon Synapse"):
    print_header("KAISER SOLZIE SUITE - STORYBOARD STUDIO")
    
    # 1. Initialize Directories
    logger.info("Initializing project directories...")
    ensure_storage_dirs()
    
    # 2. Script Breakdown
    print_header("STAGE 1: SCRIPT BREAKDOWN (m1_breakdown)")
    shot_list = breakdown_script(script_text)
    
    print(f"\n{BOLD}{YELLOW}Parsed Storyboard Shots:{RESET}")
    for shot in shot_list.shots:
        print(f"  - [{shot.shot_id}] ({shot.shot_type}) Duration: {shot.duration}s")
        print(f"    Visual: {shot.description}")
        if shot.dialogue:
            print(f"    Dialogue: {shot.dialogue}")
        print(f"    Camera: {shot.camera_movement} | Audio: {shot.audio_cue}\n")
        
    # 3. Dynamic Shot Factory (Proxies and Full-Res video creation)
    print_header("STAGE 2: SHOT PRODUCTION FACTORY (m4_factory)")
    logger.info("Starting individual video clip production...")
    factory_results = compile_shots_factory(shot_list.shots, project_title=shot_list.title)
    
    print(f"\n{BOLD}{YELLOW}Production Output Summary:{RESET}")
    for shot_id, info in factory_results.items():
        p_status = GREEN + "SUCCESS" + RESET if info.get("proxy_status") == "success" else "\033[91mFAILED\033[0m"
        f_status = GREEN + "SUCCESS" + RESET if info.get("full_res_status") == "success" else "\033[91mFAILED\033[0m"
        print(f"  Shot {shot_id}: Proxy [{p_status}] | Full-Res [{f_status}]")
        
    # 4. Audio-to-Video Synchronization / Analysis Placeholder
    print_header("STAGE 3: AUDIO-TO-VIDEO SYNC & ANALYSIS (m5_asva)")
    dummy_audio_path = str(PROJECT_ROOT / "storage" / "soundtrack.wav")
    sync_data = analyze_audio_sync(dummy_audio_path, shot_list.shots)
    print(f"Sync status: {sync_data['sync_status']} at {sync_data['tempo_bpm']} BPM")
    
    # 5. Non-Linear Editor Compilation (Proxy-First compilation)
    print_header("STAGE 4: NON-LINEAR TIMELINE COMPILATION (m6_nle)")
    
    # Build proxy preview first (fast check)
    logger.info("Compiling low-res proxy preview timeline...")
    proxy_compile = compile_production(shot_list.shots, output_name=f"{project_title.lower()}_proxy_cut", use_proxies=True)
    
    # Build final high-resolution compile
    logger.info("Compiling high-res final video timeline...")
    full_compile = compile_production(shot_list.shots, output_name=f"{project_title.lower()}_final_cut", use_proxies=False)
    
    # 6. Pipeline Summary
    print_header("STAGE 5: FINAL TIMELINE SUMMARY")
    print(f"{BOLD}Proxy Compile Cut:{RESET}")
    if proxy_compile.get("status") == "success":
        print(f"  {GREEN}✔ Created successfully{RESET}")
        print(f"  Path: {proxy_compile.get('output_path')}")
    else:
        print(f"  \033[91m✘ Failed: {proxy_compile.get('error')}{RESET}")
        
    print(f"\n{BOLD}Final High-Res Cut:{RESET}")
    if full_compile.get("status") == "success":
        print(f"  {GREEN}✔ Created successfully{RESET}")
        print(f"  Path: {full_compile.get('output_path')}")
    else:
        print(f"  \033[91m✘ Failed: {full_compile.get('error')}{RESET}")
        
    print_footer()

if __name__ == "__main__":
    run_pipeline(DEMO_SCRIPT)
