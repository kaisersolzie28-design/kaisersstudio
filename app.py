import os
import sys
import logging
import streamlit as st
from pathlib import Path
from PIL import Image

# Add root folder to sys.path so modules can import correctly when running via streamlit
sys.path.append(str(Path(__file__).resolve().parent))

from modules.pipeline_utils import PROJECT_ROOT, ensure_storage_dirs
from modules.m1_breakdown import breakdown_script, Shot
from modules.m4_factory import compile_shots_factory, generate_storyboard_card
from modules.m5_asva import analyze_audio_sync
from modules.m6_nle import compile_production

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("StoryboardStudio.App")

# Page configuration
st.set_page_config(
    page_title="Kaiser Solzie Suite - Storyboard Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Deep dark Tokyo-night theme styling overrides
st.markdown("""
<style>
    .main {
        background-color: #12131C;
        color: #C0CAF5;
    }
    .stAppHeader {
        background-color: #12131C;
    }
    h1, h2, h3, h4, h5, h6 {
        color: #7AA2F7 !important;
        font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
    }
    .stButton>button {
        background-color: #1A1B26;
        color: #7AA2F7;
        border: 2px solid #7AA2F7;
        border-radius: 8px;
        font-weight: bold;
        transition: all 0.3s ease;
    }
    .stButton>button:hover {
        background-color: #7AA2F7;
        color: #12131C;
        box-shadow: 0px 0px 10px #7AA2F7;
    }
    .card-container {
        background-color: #1A1B26;
        border-radius: 12px;
        padding: 15px;
        border-left: 5px solid #BB9AF3;
        margin-bottom: 15px;
    }
</style>
""", unsafe_allow_html=True)

# Initialize project directories
ensure_storage_dirs()

# Initialize Session States
if "shot_list" not in st.session_state:
    st.session_state.shot_list = None
if "factory_results" not in st.session_state:
    st.session_state.factory_results = None
if "compiled_proxy" not in st.session_state:
    st.session_state.compiled_proxy = None
if "compiled_final" not in st.session_state:
    st.session_state.compiled_final = None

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
"""

# --- SIDEBAR PANELS ---
st.sidebar.markdown(f"## 🛠️ Suite Settings")

# API Keys Configuration
api_key_input = st.sidebar.text_input(
    "Gemini API Key",
    value=os.getenv("GEMINI_API_KEY", ""),
    type="password",
    help="Provide your Gemini API key. If left blank, the suite runs in offline/mock simulation mode."
)
if api_key_input:
    os.environ["GEMINI_API_KEY"] = api_key_input

st.sidebar.markdown("---")
st.sidebar.markdown("### ℹ️ Operations Panel")
st.sidebar.markdown(
    "This web suite compiles dynamic video cards representing storyboard sequences. "
    "It implements **Proxy-First** compilation which generates low-resolution cuts "
    "to preview edits instantly, and compiles high-resolution models for release."
)

if st.sidebar.button("🧹 Reset Application"):
    st.session_state.shot_list = None
    st.session_state.factory_results = None
    st.session_state.compiled_proxy = None
    st.session_state.compiled_final = None
    st.rerun()

# --- MAIN DASHBOARD INTERFACE ---
st.title("🎬 Kaiser Solzie Suite — Storyboard Studio")

tab1, tab2, tab3 = st.tabs(["📝 Script & Breakdown", "🖼️ Storyboard Canvas", "🎥 Production & Compile"])

# TAB 1: SCRIPT ENTRY & PARSING
with tab1:
    col_left, col_right = st.columns([2, 1])
    
    with col_left:
        st.subheader("1. Enter Project Script")
        project_title = st.text_input("Project Name", value="Neon Synapse")
        script_text = st.text_area(
            "Screenplay Screen Text", 
            value=DEMO_SCRIPT, 
            height=300,
            help="Write your shots format sequentially. Include visual descriptions, dialogue, camera movements, and cue lines."
        )
        
        if st.button("🚀 Process Script & Generate Breakdown"):
            with st.spinner("Analyzing screenplay and structuring shot elements..."):
                # Run breakdown
                st.session_state.shot_list = breakdown_script(script_text)
                st.session_state.factory_results = None
                st.session_state.compiled_proxy = None
                st.session_state.compiled_final = None
                st.success("Script parsed successfully! Proceed to Storyboard Canvas.")
                st.rerun()

    with col_right:
        st.subheader("💡 Script Structuring Tips")
        st.markdown(
            """
            To get the best results from the AI breakdown module:
            - **Demarcate Shots**: Clearly state `SHOT 1:`, `SHOT 2:` etc.
            - **Include Camera directions**: Specify pan, tilt, zoom, static.
            - **Visual Details**: Describe lighting, color schemes, and subject matter clearly.
            - **Durations**: Add numeric values like `Duration: 4.5` (seconds).
            """
        )
        
        if st.session_state.shot_list:
            st.metric("Total Shot Count", len(st.session_state.shot_list.shots))
            total_time = sum(s.duration for s in st.session_state.shot_list.shots)
            st.metric("Est. Runtime", f"{total_time:.2f} seconds")

# TAB 2: STORYBOARD CARD GRID VIEW
with tab2:
    st.subheader("🖼️ Interactive Storyboard Canvas")
    
    if not st.session_state.shot_list:
        st.info("Please process a screenplay in the 'Script & Breakdown' tab first.")
    else:
        st.markdown("Here is the visual card structure generated for each storyboard frame:")
        
        # Grid View
        cols = st.columns(3)
        for idx, shot in enumerate(st.session_state.shot_list.shots):
            col = cols[idx % 3]
            
            with col:
                st.markdown(f"### Shot {shot.shot_id}: {shot.shot_type}")
                
                # Render a live Pillow image card to view on-screen
                card_img = generate_storyboard_card(shot, project_title=st.session_state.shot_list.title, width=960, height=540)
                st.image(card_img, use_column_width=True)
                
                with st.expander("Details"):
                    st.write(f"**Visuals:** {shot.description}")
                    st.write(f"**Camera:** {shot.camera_movement or 'Static'}")
                    st.write(f"**Audio:** {shot.audio_cue or 'None'}")
                    if shot.dialogue:
                        st.write(f"**Dialogue:** *\"{shot.dialogue}\"*")
                    st.write(f"**Duration:** {shot.duration:.1f}s")

# TAB 3: VIDEO COMPILATION PANEL
with tab3:
    st.subheader("🎥 Video Production Factory")
    
    if not st.session_state.shot_list:
        st.info("Please process a screenplay in the 'Script & Breakdown' tab first.")
    else:
        col_comp_left, col_comp_right = st.columns([1, 2])
        
        with col_comp_left:
            st.markdown("### Production Controls")
            
            # Step 1: Render individual video files
            if st.button("🎬 Step 1: Generate Shot Video Clips"):
                with st.spinner("Rendering storyboard video cards..."):
                    results = compile_shots_factory(st.session_state.shot_list.shots, project_title=st.session_state.shot_list.title)
                    st.session_state.factory_results = results
                    st.success("All individual shot files generated successfully!")
                    st.rerun()
                    
            if st.session_state.factory_results:
                st.markdown("#### Shot Renders Status")
                for shot_id, info in st.session_state.factory_results.items():
                    if info.get("proxy_status") == "success":
                        st.markdown(f"Shot {shot_id}: ✅ Ready (Proxy & Full-Res)")
                    else:
                        st.markdown(f"Shot {shot_id}: ❌ Rendering Failed")
                        
            st.markdown("---")
            
            # Step 2: Compile cuts
            st.markdown("### Compilation Timeline")
            
            if st.button("⚡ Compile Draft Cut (Proxy First)"):
                if not st.session_state.factory_results:
                    st.error("Please generate the shot video clips first.")
                else:
                    with st.spinner("Compiling proxy draft..."):
                        c_result = compile_production(st.session_state.shot_list.shots, output_name=f"{project_title.lower()}_proxy_cut", use_proxies=True)
                        if c_result.get("status") == "success":
                            st.session_state.compiled_proxy = c_result.get("output_path")
                            st.success("Proxy draft cut compiled successfully!")
                        else:
                            st.error(f"Compilation failed: {c_result.get('error')}")
                            
            if st.button("🔥 Compile Final Cut (High-Res)"):
                if not st.session_state.factory_results:
                    st.error("Please generate the shot video clips first.")
                else:
                    with st.spinner("Compiling full resolution render..."):
                        c_result = compile_production(st.session_state.shot_list.shots, output_name=f"{project_title.lower()}_final_cut", use_proxies=False)
                        if c_result.get("status") == "success":
                            st.session_state.compiled_final = c_result.get("output_path")
                            st.success("High-res final cut compiled successfully!")
                        else:
                            st.error(f"Compilation failed: {c_result.get('error')}")

        with col_comp_right:
            st.markdown("### Interactive Player View")
            
            # Show players for compiled videos
            if st.session_state.compiled_proxy:
                st.markdown("#### ⚡ Draft Video Preview (Low-Res Proxy)")
                # Streamlit video player accepts file paths directly if local
                st.video(st.session_state.compiled_proxy)
                st.caption(f"Location: `{st.session_state.compiled_proxy}`")
                
            if st.session_state.compiled_final:
                st.markdown("#### 🔥 Final Production Video Preview (Full-Res)")
                st.video(st.session_state.compiled_final)
                st.caption(f"Location: `{st.session_state.compiled_final}`")
                
            if not st.session_state.compiled_proxy and not st.session_state.compiled_final:
                st.info("Run a compilation in the control panel to play output videos here.")
