#!/usr/bin/env python3
"""
Entry point for doc-ingestor-mcp server
"""

import asyncio
import argparse
import logging
import sys
from pathlib import Path

from .server import DocIngestorMCPServer
from .config import load_config
from .utils import setup_logging, ensure_directories


async def main():
    parser = argparse.ArgumentParser(description="Document Ingestor MCP Server")
    parser.add_argument(
        "--config", 
        type=str, 
        default="config.yaml",
        help="Path to configuration file"
    )
    parser.add_argument(
        "--debug", 
        action="store_true",
        help="Enable debug logging"
    )
    
    args = parser.parse_args()
    
    # Load configuration
    try:
        config = load_config(args.config)
    except Exception as e:
        print(f"Error loading config: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Override log level if debug flag is set
    if args.debug:
        config.logging.level = "DEBUG"
    
    # Setup logging and directories
    setup_logging(config.logging)
    ensure_directories(config)
    
    logger = logging.getLogger(__name__)
    logger.info(f"Starting {config.server.name} v{config.server.version}")
    
    # Create and run server
    server = DocIngestorMCPServer(config)
    
    try:
        await server.run()
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Server error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())