import os
import json
import logging
from typing import List, Optional
from pydantic import BaseModel, Field
import google.generativeai as genai

from modules.pipeline_utils import gemini_retry_decorator

logger = logging.getLogger("StoryboardStudio.Breakdown")

class Shot(BaseModel):
    shot_id: str = Field(..., description="Unique sequential ID for the shot, e.g., '1', '2', '3'")
    shot_type: str = Field(..., description="Camera shot type (e.g., Wide Shot, Medium Shot, Close-up, POV)")
    description: str = Field(..., description="Detailed visual description of the storyboard frame")
    duration: float = Field(..., description="Target duration of this shot in seconds")
    dialogue: Optional[str] = Field(None, description="Any dialogue spoken in this shot")
    audio_cue: Optional[str] = Field(None, description="Sound effects, background music or ambient audio cues")
    camera_movement: Optional[str] = Field(None, description="Camera motion (e.g., Static, Pan Left, Zoom In, Tracking)")

class ShotList(BaseModel):
    title: str = Field(..., description="Title of the script or project")
    shots: List[Shot] = Field(..., description="Chronological sequence of shots breaking down the script")

def get_mock_breakdown(script_text: str) -> ShotList:
    """Fallback generator to simulate Gemini's structured response when offline or key is missing."""
    logger.info("Using mock breakdown fallback (offline mode / missing API key)")
    lines = [line.strip() for line in script_text.split("\n") if line.strip()]
    title = "Untitled Production"
    if lines and not lines[0].startswith("[") and len(lines[0]) < 50:
        title = lines[0]
        lines = lines[1:]

    shots = []
    # If no lines parsed, supply a default set
    if not lines:
        lines = [
            "A wide shot of an empty music recording studio with dim purple neon lights.",
            "Close-up of a synthesizer keyboard as a hand begins to play a soft melody.",
            "A tracking shot following the artist walking towards the microphone."
        ]

    shot_types = ["Wide Shot", "Medium Shot", "Close-up", "Tracking Shot", "POV"]
    movements = ["Static", "Pan Left", "Zoom In", "Tracking", "Pan Right"]

    for i, line in enumerate(lines[:10]):  # Cap at 10 shots for mock fallback
        shot_id = str(i + 1)
        shots.append(Shot(
            shot_id=shot_id,
            shot_type=shot_types[i % len(shot_types)],
            description=line,
            duration=3.0 + (i * 0.5) % 4.0,  # dynamic durations between 3s and 7s
            dialogue=f"Line of dialogue for shot {shot_id}" if i % 2 == 1 else None,
            audio_cue=f"Ambient synth pad cue {shot_id}" if i % 3 == 0 else "Background music continues",
            camera_movement=movements[i % len(movements)]
        ))

    return ShotList(title=title, shots=shots)

@gemini_retry_decorator()
def _call_gemini_api(model_name: str, prompt: str) -> str:
    """Execute the generative AI API call with structured schema constraints and retry wrapper."""
    model = genai.GenerativeModel(model_name)
    response = model.generate_content(
        prompt,
        generation_config={
            "response_mime_type": "application/json",
            "response_schema": ShotList,
        }
    )
    return response.text

def breakdown_script(script_text: str, model_name: str = "gemini-2.0-flash") -> ShotList:
    """
    Parses a raw text script into a structured ShotList using Gemini.
    Enforces the Pydantic schema using structured output configs.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return get_mock_breakdown(script_text)

    # Initialize Gemini API
    genai.configure(api_key=api_key)
    
    prompt = (
        "You are an expert storyboard artist and cinematographer. Analyze the following script text "
        "and break it down into a chronological sequence of storyboard shots. Make sure to generate "
        "sensible durations and camera work matching the description.\n\n"
        f"Script:\n{script_text}\n"
    )
    
    logger.info(f"Sending script breakdown request to Gemini model '{model_name}'...")
    try:
        response_text = _call_gemini_api(model_name, prompt)
        data = json.loads(response_text)
        return ShotList(**data)
    except Exception as e:
        logger.error(f"Failed to break down script using Gemini API: {e}. Falling back to mock generator.")
        return get_mock_breakdown(script_text)
