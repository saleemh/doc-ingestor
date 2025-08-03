"""
Document converter using Docling
"""

import asyncio
import logging
import tempfile
import aiofiles
import httpx
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from urllib.parse import urlparse

from .config import Config
from .utils import is_url, detect_file_type, safe_filename, get_available_memory_gb


class ConversionError(Exception):
    """Exception raised during document conversion"""
    pass


class DocumentConverter:
    """Document converter using Docling with fallback strategies"""
    
    def __init__(self, config: Config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self._check_dependencies()
    
    def _check_dependencies(self) -> None:
        """Check if required dependencies are available"""
        try:
            import docling
            self.logger.info(f"Docling version: {docling.__version__}")
        except ImportError:
            raise ConversionError("Docling is not installed")
        
        # Check MLX availability
        if self.config.docling.performance.enable_mlx:
            try:
                import mlx
                self.logger.info("MLX acceleration available")
            except ImportError:
                self.logger.warning("MLX not available, falling back to CPU")
    
    async def convert_document(
        self,
        source: str,
        pipeline: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Convert document to markdown
        
        Args:
            source: File path or URL
            pipeline: Processing pipeline (standard, vlm, asr)
            options: Additional processing options
            
        Returns:
            Markdown content as string
        """
        options = options or {}
        
        # Auto-detect pipeline if not specified
        if not pipeline and self.config.docling.auto_detect_pipeline:
            _, suggested_pipeline = detect_file_type(source)
            pipeline = suggested_pipeline
            self.logger.info(f"Auto-detected pipeline: {pipeline}")
        
        pipeline = pipeline or self.config.docling.default_pipeline
        
        try:
            # Download file if it's a URL
            local_path = await self._prepare_source(source)
            
            # Convert document
            markdown_content = await self._convert_with_pipeline(
                local_path, pipeline, options
            )
            
            return markdown_content
            
        except Exception as e:
            error_msg = f"Conversion failed: {str(e)}"
            self.logger.error(error_msg)
            
            # Try fallback strategies
            if self.config.error_handling.enable_pipeline_fallback:
                fallback_content = await self._try_fallback_strategies(
                    source, pipeline, options, str(e)
                )
                if fallback_content:
                    return fallback_content
            
            raise ConversionError(error_msg)
        
        finally:
            # Cleanup temporary files
            if is_url(source) and 'local_path' in locals():
                await self._cleanup_temp_file(local_path)
    
    async def _prepare_source(self, source: str) -> str:
        """Prepare source file for processing (download if URL)"""
        if not is_url(source):
            # Local file
            if not Path(source).exists():
                raise ConversionError(f"File not found: {source}")
            return source
        
        # Download from URL
        return await self._download_file(source)
    
    async def _download_file(self, url: str) -> str:
        """Download file from URL to temporary location"""
        self.logger.info(f"Downloading file from: {url}")
        
        # Validate URL scheme
        parsed = urlparse(url)
        if parsed.scheme not in self.config.files.allowed_url_schemes:
            raise ConversionError(f"URL scheme not allowed: {parsed.scheme}")
        
        # Create temporary file
        temp_dir = Path(self.config.server.temp_dir)
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate safe filename
        filename = safe_filename(Path(parsed.path).name) or "downloaded_file"
        temp_path = temp_dir / f"download_{filename}"
        
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self.config.files.max_download_timeout_seconds)
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                
                async with aiofiles.open(temp_path, 'wb') as f:
                    async for chunk in response.aiter_bytes():
                        await f.write(chunk)
            
            self.logger.info(f"Downloaded {url} to {temp_path}")
            return str(temp_path)
            
        except Exception as e:
            await self._cleanup_temp_file(str(temp_path))
            raise ConversionError(f"Download failed: {str(e)}")
    
    async def _convert_with_pipeline(
        self,
        file_path: str,
        pipeline: str,
        options: Dict[str, Any]
    ) -> str:
        """Convert document using specified pipeline"""
        self.logger.info(f"Converting {file_path} with {pipeline} pipeline")
        
        # Run conversion in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._sync_convert,
            file_path,
            pipeline,
            options
        )
    
    def _sync_convert(
        self,
        file_path: str,
        pipeline: str,
        options: Dict[str, Any]
    ) -> str:
        """Synchronous conversion (runs in thread pool)"""
        try:
            from docling.document_converter import DocumentConverter, PdfFormatOption
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            
            # Configure converter based on pipeline
            converter_options = self._build_converter_options(pipeline, options)
            converter = DocumentConverter(format_options=converter_options)
            
            # Convert document
            result = converter.convert(file_path)
            doc = result.document
            
            # Export to markdown
            markdown_content = doc.export_to_markdown()
            
            self.logger.info(f"Conversion completed: {len(markdown_content)} characters")
            return markdown_content
            
        except Exception as e:
            self.logger.error(f"Docling conversion error: {e}")
            raise ConversionError(f"Docling conversion failed: {str(e)}")
    
    def _build_converter_options(
        self,
        pipeline: str,
        user_options: Dict[str, Any]
    ) -> Dict[InputFormat, Any]:
        """Build converter options based on pipeline and user preferences"""
        options = {}
        
        if pipeline == "standard":
            options.update(self._build_standard_options(user_options))
        elif pipeline == "vlm":
            options.update(self._build_vlm_options(user_options))
        elif pipeline == "asr":
            options.update(self._build_asr_options(user_options))
        else:
            self.logger.warning(f"Unknown pipeline: {pipeline}, using standard")
            options.update(self._build_standard_options(user_options))
        
        return options
    
    def _build_standard_options(self, user_options: Dict[str, Any]) -> Dict[InputFormat, Any]:
        """Build options for standard pipeline"""
        from docling.document_converter import PdfFormatOption
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.datamodel.base_models import InputFormat
        
        # Create pipeline options
        pipeline_options = PdfPipelineOptions()
        
        # Configure OCR
        ocr_enabled = user_options.get('ocr_enabled', self.config.docling.auto_detect_ocr)
        pipeline_options.do_ocr = ocr_enabled
        
        # Configure enrichments
        if user_options.get('enable_enrichments', False):
            pipeline_options.do_code_enrichment = True
            pipeline_options.do_formula_enrichment = True
        
        # Configure table mode
        table_mode = user_options.get('table_mode', self.config.docling.table.default_mode)
        # Note: TableFormer mode configuration would go here
        
        # PDF backend selection
        pdf_backend = user_options.get('pdf_backend', self.config.docling.pdf.default_backend)
        # Note: Backend configuration would go here
        
        return {
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    
    def _build_vlm_options(self, user_options: Dict[str, Any]) -> Dict[InputFormat, Any]:
        """Build options for VLM pipeline"""
        try:
            from docling.document_converter import PdfFormatOption
            from docling.pipeline.vlm_pipeline import VlmPipeline
            from docling.datamodel.pipeline_options import VlmPipelineOptions
            from docling.datamodel import vlm_model_specs
            from docling.datamodel.base_models import InputFormat
            
            # Use MLX if available and enabled
            vlm_model = vlm_model_specs.SMOLDOCLING_MLX if self.config.docling.performance.enable_mlx else vlm_model_specs.SMOLDOCLING_TRANSFORMERS
            
            pipeline_options = VlmPipelineOptions(vlm_options=vlm_model)
            
            return {
                InputFormat.PDF: PdfFormatOption(
                    pipeline_cls=VlmPipeline,
                    pipeline_options=pipeline_options
                )
            }
        except ImportError as e:
            self.logger.error(f"VLM pipeline not available: {e}")
            return self._build_standard_options(user_options)
    
    def _build_asr_options(self, user_options: Dict[str, Any]) -> Dict[InputFormat, Any]:
        """Build options for ASR pipeline"""
        try:
            from docling.document_converter import AudioFormatOption
            from docling.pipeline.asr_pipeline import AsrPipeline
            from docling.datamodel.pipeline_options import AsrPipelineOptions
            from docling.datamodel.base_models import InputFormat
            
            # Configure ASR model
            asr_model = user_options.get('asr_model', 'whisper_small')
            pipeline_options = AsrPipelineOptions()
            
            return {
                InputFormat.AUDIO: AudioFormatOption(
                    pipeline_cls=AsrPipeline,
                    pipeline_options=pipeline_options
                )
            }
        except ImportError as e:
            self.logger.error(f"ASR pipeline not available: {e}")
            return self._build_standard_options(user_options)
    
    async def _try_fallback_strategies(
        self,
        source: str,
        original_pipeline: str,
        options: Dict[str, Any],
        original_error: str
    ) -> Optional[str]:
        """Try fallback strategies when conversion fails"""
        self.logger.info("Attempting fallback strategies...")
        
        fallback_strategies = []
        
        # Pipeline fallbacks
        if original_pipeline == "vlm":
            fallback_strategies.append(("standard", "VLM failed, trying standard pipeline"))
        elif original_pipeline == "standard":
            # Try different backends
            if options.get('pdf_backend') != self.config.docling.pdf.fallback_backend:
                new_options = options.copy()
                new_options['pdf_backend'] = self.config.docling.pdf.fallback_backend
                fallback_strategies.append(("standard", "Trying fallback PDF backend"))
        
        # Try each fallback strategy
        for strategy_pipeline, strategy_desc in fallback_strategies:
            try:
                self.logger.info(f"Fallback strategy: {strategy_desc}")
                local_path = await self._prepare_source(source)
                result = await self._convert_with_pipeline(local_path, strategy_pipeline, options)
                self.logger.info("Fallback strategy succeeded")
                return result
            except Exception as e:
                self.logger.warning(f"Fallback strategy failed: {e}")
                continue
            finally:
                if is_url(source) and 'local_path' in locals():
                    await self._cleanup_temp_file(local_path)
        
        return None
    
    async def _cleanup_temp_file(self, file_path: str) -> None:
        """Clean up temporary file"""
        try:
            path = Path(file_path)
            if path.exists() and path.parent == Path(self.config.server.temp_dir):
                path.unlink()
                self.logger.debug(f"Cleaned up temp file: {file_path}")
        except Exception as e:
            self.logger.warning(f"Failed to cleanup temp file {file_path}: {e}")
    
    def get_supported_formats(self) -> Dict[str, Any]:
        """Get supported input and output formats"""
        return {
            "input_formats": [
                "pdf", "docx", "xlsx", "pptx", "html", "htm", "xhtml",
                "md", "markdown", "csv", "png", "jpg", "jpeg", "tiff",
                "tif", "bmp", "webp", "mp3", "wav", "m4a", "flac", "xml"
            ],
            "output_formats": ["markdown", "html", "json", "text", "doctags"],
            "pipelines": ["standard", "vlm", "asr"]
        }