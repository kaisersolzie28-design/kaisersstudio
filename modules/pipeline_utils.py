import os
import logging
from pathlib import Path
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("StoryboardStudio")

# Load environment variables
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Ensure storage directories exist
STORAGE_DIR = PROJECT_ROOT / "storage"
PROXIES_DIR = STORAGE_DIR / "proxies"
FULL_RES_DIR = STORAGE_DIR / "full_res"

def ensure_storage_dirs():
    """Ensure directory structure is present for output files."""
    PROXIES_DIR.mkdir(parents=True, exist_ok=True)
    FULL_RES_DIR.mkdir(parents=True, exist_ok=True)

def get_proxy_path(shot_id: str) -> Path:
    """Return the expected path for a low-res proxy file."""
    return PROXIES_DIR / f"shot_{shot_id}_proxy.mp4"

def get_full_res_path(shot_id: str) -> Path:
    """Return the expected path for a full-res rendering file."""
    return FULL_RES_DIR / f"shot_{shot_id}_full.mp4"

def has_proxy(shot_id: str) -> bool:
    """Check if a low-resolution proxy exists for a given shot ID."""
    path = get_proxy_path(shot_id)
    exists = path.exists() and path.stat().st_size > 0
    if exists:
        logger.info(f"Proxy found for shot {shot_id}: {path}")
    else:
        logger.info(f"Proxy NOT found for shot {shot_id}")
    return exists

# Dynamically resolve Google API exception if possible, fallback to standard Exception
try:
    from google.api_core.exceptions import GoogleAPICallError, ResourceExhausted
    RETRY_EXCEPTIONS = (GoogleAPICallError, ResourceExhausted)
except ImportError:
    RETRY_EXCEPTIONS = (Exception,)

def gemini_retry_decorator():
    """Tenacity retry decorator configured for rate limits and transient Gemini API issues."""
    return retry(
        reraise=True,
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(RETRY_EXCEPTIONS),
        before_sleep=lambda retry_state: logger.warning(
            f"API call failed. Retrying in {retry_state.next_action.sleep} seconds..."
        )
    )
