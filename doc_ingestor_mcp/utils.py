"""
Utility functions for doc-ingestor-mcp
"""

import logging
import logging.handlers
import os
import shutil
import time
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse

from .config import Config, LoggingConfig


def setup_logging(logging_config: LoggingConfig) -> None:
    """Setup logging configuration"""
    # Ensure log directory exists
    log_file = Path(logging_config.file)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, logging_config.level.upper()))
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, logging_config.level.upper()))
    console_formatter = logging.Formatter(logging_config.format)
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)
    
    # File handler with rotation
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=logging_config.max_file_size_mb * 1024 * 1024,
        backupCount=logging_config.backup_count
    )
    file_handler.setLevel(getattr(logging, logging_config.level.upper()))
    file_formatter = logging.Formatter(logging_config.format)
    file_handler.setFormatter(file_formatter)
    root_logger.addHandler(file_handler)


def ensure_directories(config: Config) -> None:
    """Ensure required directories exist"""
    # Create temp directory
    temp_dir = Path(config.server.temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    # Create logs directory
    log_file = Path(config.logging.file)
    log_file.parent.mkdir(parents=True, exist_ok=True)


def is_url(source: str) -> bool:
    """Check if source is a URL"""
    try:
        result = urlparse(source)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def get_file_extension(file_path: str) -> str:
    """Get file extension from path or URL"""
    # Handle URLs
    if is_url(file_path):
        parsed = urlparse(file_path)
        path = parsed.path
    else:
        path = file_path
    
    return Path(path).suffix.lower()


def detect_file_type(source: str) -> Tuple[str, str]:
    """
    Detect file type and suggest pipeline based on extension
    Returns: (file_type, suggested_pipeline)
    """
    ext = get_file_extension(source)
    
    # File type mappings
    file_type_map = {
        '.pdf': 'pdf',
        '.docx': 'docx',
        '.xlsx': 'xlsx', 
        '.pptx': 'pptx',
        '.html': 'html',
        '.htm': 'html',
        '.xhtml': 'html',
        '.md': 'md',
        '.markdown': 'md',
        '.csv': 'csv',
        '.png': 'image',
        '.jpg': 'image',
        '.jpeg': 'image',
        '.tiff': 'image',
        '.tif': 'image',
        '.bmp': 'image',
        '.webp': 'image',
        '.mp3': 'audio',
        '.wav': 'audio',
        '.m4a': 'audio',
        '.flac': 'audio',
        '.xml': 'xml',
        '.json': 'json',
    }
    
    # Pipeline suggestions
    pipeline_map = {
        'pdf': 'standard',
        'docx': 'standard',
        'xlsx': 'standard',
        'pptx': 'standard',
        'html': 'standard',
        'md': 'standard',
        'csv': 'standard',
        'image': 'vlm',  # Images often benefit from VLM
        'audio': 'asr',
        'xml': 'standard',
        'json': 'standard',
    }
    
    file_type = file_type_map.get(ext, 'unknown')
    suggested_pipeline = pipeline_map.get(file_type, 'standard')
    
    return file_type, suggested_pipeline


def cleanup_temp_files(temp_dir: str, max_age_hours: int = 24) -> None:
    """Clean up old temporary files"""
    temp_path = Path(temp_dir)
    if not temp_path.exists():
        return
    
    max_age_seconds = max_age_hours * 3600
    current_time = time.time()
    
    for file_path in temp_path.iterdir():
        try:
            if file_path.is_file():
                file_age = current_time - file_path.stat().st_mtime
                if file_age > max_age_seconds:
                    file_path.unlink()
            elif file_path.is_dir():
                # Remove empty directories or very old ones
                try:
                    if not any(file_path.iterdir()):
                        file_path.rmdir()
                except OSError:
                    pass
        except Exception as e:
            logging.getLogger(__name__).warning(f"Failed to clean up {file_path}: {e}")


def get_available_memory_gb() -> float:
    """Get available system memory in GB"""
    try:
        import psutil
        memory = psutil.virtual_memory()
        return memory.available / (1024**3)
    except ImportError:
        # Fallback estimate
        return 4.0


def check_mlx_availability() -> bool:
    """Check if MLX is available on the system"""
    try:
        import mlx
        return True
    except ImportError:
        return False


def generate_job_id() -> str:
    """Generate a unique job ID"""
    import uuid
    return str(uuid.uuid4())[:8]


def safe_filename(filename: str) -> str:
    """Create a safe filename by removing problematic characters"""
    import re
    # Remove or replace problematic characters
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Limit length
    if len(safe_name) > 200:
        name, ext = os.path.splitext(safe_name)
        safe_name = name[:200-len(ext)] + ext
    return safe_name