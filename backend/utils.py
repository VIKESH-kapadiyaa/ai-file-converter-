"""
utils.py — File helper utilities
Handles: extension detection, format validation, file cleanup, size checks
"""

import os
import glob


# ── Supported format map ──────────────────────────────────────────────────────
SUPPORTED_CONVERSIONS: dict[str, list[str]] = {
    "pdf":  ["docx", "txt", "pptx"],
    "docx": ["pdf", "txt", "odt"],
    "doc":  ["pdf", "txt"],
    "pptx": ["pdf"],
    "ppt":  ["pdf"],
    "xlsx": ["pdf", "csv"],
    "xls":  ["pdf", "csv"],
    "txt":  ["pdf", "docx"],
    "rtf":  ["pdf"],
    "odt":  ["pdf"],
}

VALID_INPUT_FORMATS  = list(SUPPORTED_CONVERSIONS.keys())
VALID_OUTPUT_FORMATS = ["pdf", "docx", "pptx", "xlsx", "txt", "csv", "odt", "rtf"]


# ── Helpers ───────────────────────────────────────────────────────────────────

def get_file_extension(filepath: str) -> str:
    """Return lowercase extension WITHOUT the leading dot. e.g. 'pdf'"""
    _, ext = os.path.splitext(filepath)
    return ext.lstrip(".").lower()


def get_supported_input_formats() -> list[str]:
    """All valid input extensions."""
    return VALID_INPUT_FORMATS


def get_supported_output_formats(input_ext: str) -> list[str]:
    """Valid output formats for a given input extension."""
    return SUPPORTED_CONVERSIONS.get(input_ext.lower(), [])


def is_conversion_supported(input_ext: str, output_ext: str) -> bool:
    """True if the input→output pair is supported."""
    return output_ext.lower() in get_supported_output_formats(input_ext.lower())


def is_file_too_large(content_bytes: bytes, max_mb: int = 50) -> bool:
    """True if file exceeds the size limit."""
    return len(content_bytes) > max_mb * 1024 * 1024


def cleanup_file(filepath: str) -> None:
    """Safely delete a single file (no error if already gone)."""
    try:
        if filepath and os.path.exists(filepath):
            os.remove(filepath)
    except Exception:
        pass


def cleanup_dir(directory: str) -> None:
    """Delete ALL files inside a directory (not the dir itself)."""
    for f in glob.glob(os.path.join(directory, "*")):
        try:
            os.remove(f)
        except Exception:
            pass


def get_formats_map() -> dict:
    """Return the full supported conversions map (for /formats endpoint)."""
    return SUPPORTED_CONVERSIONS
