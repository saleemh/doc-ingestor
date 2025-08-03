"""
Configuration management for doc-ingestor-mcp
"""

import yaml
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field


class ServerConfig(BaseModel):
    name: str = "doc-ingestor-mcp"
    version: str = "1.0.0"
    max_queue_size: int = 3
    temp_dir: str = "./temp"


class OCRConfig(BaseModel):
    default_engine: str = "easyocr"
    default_languages: List[str] = ["eng"]


class PDFConfig(BaseModel):
    default_backend: str = "dlparse_v4"
    fallback_backend: str = "pypdfium2"


class TableConfig(BaseModel):
    default_mode: str = "accurate"


class PerformanceConfig(BaseModel):
    max_memory_gb: int = 6
    enable_mlx: bool = True
    num_threads: int = 4


class DoclingConfig(BaseModel):
    default_pipeline: str = "standard"
    auto_detect_pipeline: bool = True
    auto_detect_ocr: bool = True
    ocr: OCRConfig = Field(default_factory=OCRConfig)
    pdf: PDFConfig = Field(default_factory=PDFConfig)
    table: TableConfig = Field(default_factory=TableConfig)
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)


class LoggingConfig(BaseModel):
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file: str = "./logs/server.log"
    max_file_size_mb: int = 10
    backup_count: int = 5


class FilesConfig(BaseModel):
    max_download_timeout_seconds: int = 600
    allowed_url_schemes: List[str] = ["http", "https", "ftp"]
    temp_file_cleanup_hours: int = 24


class ErrorHandlingConfig(BaseModel):
    enable_pipeline_fallback: bool = True
    enable_backend_fallback: bool = True
    max_retries: int = 3
    retry_delay_seconds: int = 2


class Config(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    docling: DoclingConfig = Field(default_factory=DoclingConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    files: FilesConfig = Field(default_factory=FilesConfig)
    error_handling: ErrorHandlingConfig = Field(default_factory=ErrorHandlingConfig)


def load_config(config_path: str) -> Config:
    """Load configuration from YAML file"""
    config_file = Path(config_path)
    
    if not config_file.exists():
        # Return default config if file doesn't exist
        return Config()
    
    try:
        with open(config_file, 'r') as f:
            config_data = yaml.safe_load(f)
        
        return Config(**config_data)
    except Exception as e:
        raise ValueError(f"Invalid configuration file: {e}")