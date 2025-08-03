# Quick Installation Guide

## 1. Setup Environment
```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Mac/Linux
# venv\Scripts\activate   # On Windows

# Install dependencies
pip install -r requirements.txt
pip install docling
```

## 2. Optional: Install MLX for Apple Silicon
```bash
pip install docling[mlx]
```

## 3. Optional: Install Additional OCR Engines
```bash
# EasyOCR (recommended)
pip install easyocr

# Tesseract (via homebrew on Mac)
brew install tesseract
```

## 4. Test Installation
```bash
# Run test suite
python test_server.py

# Or test individual components
python -c "import docling; print('Docling OK')"
python -c "from doc_ingestor_mcp.server import DocIngestorMCPServer; print('MCP Server OK')"
```

## 5. Configure Claude Desktop
Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "doc-ingestor": {
      "command": "python",
      "args": ["-m", "doc_ingestor_mcp"],
      "cwd": "/path/to/your/doc-ingestor-mcp"
    }
  }
}
```

## 6. Start Using
- Restart Claude Desktop
- In a new conversation, try: "Can you convert this document to markdown?"
- Upload a PDF, DOCX, or image file
- The server will automatically process it using Docling

## Troubleshooting
- Check `./logs/server.log` for detailed logs
- Run with `--debug` flag for verbose output
- Ensure all dependencies are installed in the correct virtual environment