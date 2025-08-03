"""
Main MCP server implementation for doc-ingestor-mcp
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Sequence

import mcp.server.stdio
import mcp.types as types
from mcp.server import NotificationOptions, Server

from .config import Config
from .converter import DocumentConverter, ConversionError
from .queue import JobQueue
from .utils import cleanup_temp_files


class DocIngestorMCPServer:
    """MCP Server for document ingestion using Docling"""
    
    def __init__(self, config: Config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.converter = DocumentConverter(config)
        self.job_queue = JobQueue(max_size=config.server.max_queue_size)
        
        # Initialize MCP server
        self.server = Server(config.server.name)
        self._register_tools()
        self._start_background_tasks()
    
    def _register_tools(self) -> None:
        """Register MCP tools"""
        
        @self.server.list_tools()
        async def handle_list_tools() -> List[types.Tool]:
            """List available tools"""
            return [
                types.Tool(
                    name="convert_document",
                    description="Convert any document (PDF, DOCX, images, etc.) to Markdown using Docling",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "source": {
                                "type": "string",
                                "description": "File path or URL to the document to convert"
                            },
                            "pipeline": {
                                "type": "string",
                                "enum": ["standard", "vlm", "asr"],
                                "description": "Processing pipeline to use (optional, auto-detected if not specified)"
                            },
                            "options": {
                                "type": "object",
                                "description": "Additional processing options (optional)",
                                "properties": {
                                    "ocr_enabled": {"type": "boolean"},
                                    "ocr_language": {"type": "string"},
                                    "table_mode": {"type": "string", "enum": ["fast", "accurate"]},
                                    "pdf_backend": {"type": "string", "enum": ["dlparse_v4", "pypdfium2"]},
                                    "enable_enrichments": {"type": "boolean"}
                                }
                            }
                        },
                        "required": ["source"]
                    }
                ),
                types.Tool(
                    name="convert_document_advanced",
                    description="Advanced document conversion with detailed configuration options",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "source": {
                                "type": "string",
                                "description": "File path or URL to the document"
                            },
                            "pipeline": {
                                "type": "string",
                                "enum": ["standard", "vlm", "asr"],
                                "description": "Processing pipeline"
                            },
                            "ocr_enabled": {
                                "type": "boolean",
                                "description": "Enable/disable OCR"
                            },
                            "ocr_language": {
                                "type": "string",
                                "description": "OCR language codes (e.g., 'eng,spa')"
                            },
                            "table_mode": {
                                "type": "string",
                                "enum": ["fast", "accurate"],
                                "description": "Table processing mode"
                            },
                            "pdf_backend": {
                                "type": "string",
                                "enum": ["dlparse_v4", "pypdfium2"],
                                "description": "PDF processing backend"
                            },
                            "enable_enrichments": {
                                "type": "boolean",
                                "description": "Enable code/formula/picture enrichments"
                            }
                        },
                        "required": ["source"]
                    }
                ),
                types.Tool(
                    name="get_processing_status",
                    description="Get the status of a processing job",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "job_id": {
                                "type": "string",
                                "description": "Job identifier"
                            }
                        },
                        "required": ["job_id"]
                    }
                ),
                types.Tool(
                    name="list_supported_formats",
                    description="List all supported input and output formats",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                types.Tool(
                    name="get_queue_status",
                    description="Get current queue status and statistics",
                    inputSchema={
                        "type": "object", 
                        "properties": {},
                        "additionalProperties": False
                    }
                )
            ]
        
        @self.server.call_tool()
        async def handle_call_tool(
            name: str, arguments: Dict[str, Any]
        ) -> List[types.TextContent]:
            """Handle tool calls"""
            try:
                if name == "convert_document":
                    return await self._handle_convert_document(arguments)
                elif name == "convert_document_advanced":
                    return await self._handle_convert_document_advanced(arguments)
                elif name == "get_processing_status":
                    return await self._handle_get_processing_status(arguments)
                elif name == "list_supported_formats":
                    return await self._handle_list_supported_formats(arguments)
                elif name == "get_queue_status":
                    return await self._handle_get_queue_status(arguments)
                else:
                    raise ValueError(f"Unknown tool: {name}")
            
            except Exception as e:
                self.logger.error(f"Tool call error ({name}): {e}")
                return [types.TextContent(
                    type="text",
                    text=f"Error: {str(e)}"
                )]
    
    async def _handle_convert_document(self, arguments: Dict[str, Any]) -> List[types.TextContent]:
        """Handle basic document conversion"""
        source = arguments.get("source")
        pipeline = arguments.get("pipeline")
        options = arguments.get("options", {})
        
        if not source:
            raise ValueError("Missing required parameter: source")
        
        self.logger.info(f"Converting document: {source}")
        
        try:
            # Create and submit job
            job_id = self.job_queue.create_job(source, pipeline or "auto", options)
            await self.job_queue.submit_job(job_id)
            
            # Process immediately (since we have simple queue)
            job = await self.job_queue.get_next_job()
            if not job:
                raise ConversionError("Failed to start processing job")
            
            try:
                # Convert document
                markdown_content = await self.converter.convert_document(
                    job.source, job.pipeline, job.options
                )
                
                # Mark job as completed
                self.job_queue.complete_job(job.id, markdown_content)
                
                return [types.TextContent(
                    type="text",
                    text=markdown_content
                )]
                
            except Exception as e:
                self.job_queue.fail_job(job.id, str(e))
                raise
        
        except ConversionError:
            raise
        except Exception as e:
            raise ConversionError(f"Processing failed: {str(e)}")
    
    async def _handle_convert_document_advanced(self, arguments: Dict[str, Any]) -> List[types.TextContent]:
        """Handle advanced document conversion with detailed options"""
        source = arguments.get("source")
        if not source:
            raise ValueError("Missing required parameter: source")
        
        # Extract all options
        pipeline = arguments.get("pipeline", "standard")
        options = {
            "ocr_enabled": arguments.get("ocr_enabled"),
            "ocr_language": arguments.get("ocr_language"),
            "table_mode": arguments.get("table_mode"),
            "pdf_backend": arguments.get("pdf_backend"),
            "enable_enrichments": arguments.get("enable_enrichments", False)
        }
        
        # Remove None values
        options = {k: v for k, v in options.items() if v is not None}
        
        self.logger.info(f"Advanced conversion: {source} with pipeline: {pipeline}")
        
        try:
            # Create and submit job
            job_id = self.job_queue.create_job(source, pipeline, options)
            await self.job_queue.submit_job(job_id)
            
            # Process job
            job = await self.job_queue.get_next_job()
            if not job:
                raise ConversionError("Failed to start processing job")
            
            try:
                # Convert document
                markdown_content = await self.converter.convert_document(
                    job.source, job.pipeline, job.options
                )
                
                # Mark job as completed
                self.job_queue.complete_job(job.id, markdown_content)
                
                return [types.TextContent(
                    type="text",
                    text=markdown_content
                )]
                
            except Exception as e:
                self.job_queue.fail_job(job.id, str(e))
                raise
        
        except ConversionError:
            raise
        except Exception as e:
            raise ConversionError(f"Advanced processing failed: {str(e)}")
    
    async def _handle_get_processing_status(self, arguments: Dict[str, Any]) -> List[types.TextContent]:
        """Handle job status requests"""
        job_id = arguments.get("job_id")
        if not job_id:
            raise ValueError("Missing required parameter: job_id")
        
        status = self.job_queue.get_job_status(job_id)
        if not status:
            raise ValueError(f"Job not found: {job_id}")
        
        import json
        return [types.TextContent(
            type="text",
            text=json.dumps(status, indent=2)
        )]
    
    async def _handle_list_supported_formats(self, arguments: Dict[str, Any]) -> List[types.TextContent]:
        """Handle supported formats requests"""
        formats = self.converter.get_supported_formats()
        
        import json
        return [types.TextContent(
            type="text",
            text=json.dumps(formats, indent=2)
        )]
    
    async def _handle_get_queue_status(self, arguments: Dict[str, Any]) -> List[types.TextContent]:
        """Handle queue status requests"""
        status = self.job_queue.get_queue_info()
        
        import json
        return [types.TextContent(
            type="text",
            text=json.dumps(status, indent=2)
        )]
    
    def _start_background_tasks(self) -> None:
        """Start background maintenance tasks"""
        async def cleanup_task():
            """Periodic cleanup of temp files and old jobs"""
            while True:
                try:
                    # Cleanup temp files
                    cleanup_temp_files(
                        self.config.server.temp_dir,
                        self.config.files.temp_file_cleanup_hours
                    )
                    
                    # Cleanup old jobs
                    self.job_queue.cleanup_old_jobs(max_jobs=100)
                    
                    # Wait before next cleanup
                    await asyncio.sleep(3600)  # Run every hour
                    
                except Exception as e:
                    self.logger.error(f"Cleanup task error: {e}")
                    await asyncio.sleep(300)  # Wait 5 minutes on error
        
        # Start cleanup task
        asyncio.create_task(cleanup_task())
    
    async def run(self) -> None:
        """Run the MCP server"""
        self.logger.info(f"Starting {self.config.server.name} MCP server")
        
        # Use stdio transport
        async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                NotificationOptions()
            )