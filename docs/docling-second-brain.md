# Docling — Second Brain (Everything You Need to Use It for File Ingestion)
_Last updated: August 03, 2025_

**What Docling is:** An open-source toolkit (MIT-licensed) to convert messy documents into a unified, richly structured representation, then export clean **Markdown/HTML/JSON/Text/DocTags** for LLM/RAG pipelines. It supports **PDF, DOCX, PPTX, XLSX, HTML/XHTML, Markdown/AsciiDoc, CSV, images (PNG/JPEG/TIFF/BMP/WEBP), and audio (via ASR)** and more. It runs locally or can connect to remote models.  

---

## TL;DR
- Install with `pip install docling` and try:  
  ```bash
  docling my.pdf --to md
  ```
- Python one-liner:
  ```python
  from docling.document_converter import DocumentConverter
  doc = DocumentConverter().convert("my.pdf").document
  print(doc.export_to_markdown())
  ```
- Key pipelines:
  - **Standard** (default): fast, high-quality PDF & image conversion; optional OCR; advanced table & layout models.
  - **VLM pipeline**: vision-language models for end-to-end page-to-markdown/HTML/DocTags.
  - **ASR pipeline**: automatic speech recognition for audio (Whisper variants).
- For RAG: export **Doc chunks** or Markdown, then embed with LangChain/LlamaIndex integrations.
- Need an API? Run **Docling Serve** (FastAPI + UI) locally or in a container.

---

## Install & Basics
```bash
pip install docling
# Optional: accelerate on Apple Silicon with MLX (VLMs), or use CUDA where applicable
```

Minimal conversion (any local file path or URL):  
```python
from docling.document_converter import DocumentConverter
source = "https://arxiv.org/pdf/2408.09869"  # or local path
converter = DocumentConverter()
result = converter.convert(source)
doc = result.document
print(doc.export_to_markdown())   # or export_to_html(), export_to_text(), export_to_json(), export_to_doctags()
```

CLI quick start:
```bash
# Convert to Markdown (default), HTML, JSON, Text, or DocTags
docling input.pdf --to md
docling input.pdf --to html
docling input.pdf --to json
docling input.pdf --to text
docling input.pdf --to doctags
```

---

## Supported Formats (Input → Output)
**Input:** PDF; DOCX/XLSX/PPTX; Markdown; AsciiDoc; HTML/XHTML; CSV; Images (PNG/JPEG/TIFF/BMP/WEBP); **Audio**; Schema-specific XML (USPTO, JATS); Docling JSON.  
**Output:** Markdown; HTML (embedded or referenced images); JSON (lossless DoclingDocument); Text; DocTags.

Tip: Use `--image-export-mode` to control images in MD/HTML/JSON: `placeholder|embedded|referenced`.

---

## Pipelines & When to Use Them

### 1) Standard Pipeline (default)
Best for general-purpose conversion with advanced PDF understanding.
- Layout analysis (DocLayNet-based) for paragraphs, titles, lists, figures, tables.
- Table structure recovery (TableFormer).
- Optional OCR for scanned PDFs and embedded bitmaps.
- Rich **DoclingDocument** assembly + post-processing (reading order, captions, language, metadata).

**Common CLI flags:**
```bash
# Enable/disable OCR
docling input.pdf --ocr            # default True
docling input.pdf --no-ocr
docling input.pdf --force-ocr      # replace existing text with OCR text

# Choose OCR engine & languages (depends on engine):
docling input.pdf --ocr-engine easyocr --ocr-lang eng,deu

# PDF backend (parsing/rendering):
docling input.pdf --pdf-backend dlparse_v4    # or pypdfium2, dlparse_v1/v2/v4

# Table structure mode:
docling input.pdf --table-mode accurate       # or fast
```

**Python:**
```python
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.datamodel.base_models import InputFormat

pipeline_options = PdfPipelineOptions()
pipeline_options.do_code_enrichment = True          # see Enrichments
pipeline_options.do_formula_enrichment = True
converter = DocumentConverter(format_options={
    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
})
doc = converter.convert("input.pdf").document
```

### 2) VLM Pipeline (Vision-Language Models)
End-to-end “page to structured text” using VLMs (DocTags, Markdown, or HTML). Great for complex layouts, hand-written notes, screenshots.
```bash
# CLI
docling --pipeline vlm --vlm-model smoldocling input.pdf
```

```python
from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling.datamodel.pipeline_options import VlmPipelineOptions
from docling.datamodel import vlm_model_specs

pipeline_options = VlmPipelineOptions(
    vlm_options=vlm_model_specs.SMOLDOCLING_MLX  # local MLX on Apple Silicon; also supports Transformers
)
converter = DocumentConverter(format_options={
    InputFormat.PDF: PdfFormatOption(pipeline_cls=VlmPipeline, pipeline_options=pipeline_options)
})
doc = converter.convert("input.pdf").document
```

**Other VLMs:** Qwen2.5-VL 3B (MLX), Pixtral 12B (MLX/Transformers), Gemma 3 12B (MLX), Granite Vision 2B (Transformers), etc. You can also configure **remote models** via OpenAI-compatible APIs (e.g., vLLM, Ollama, watsonx.ai).

### 3) ASR Pipeline (Audio → Text/MD/JSON)
```bash
# CLI: choose Whisper size
docling --pipeline asr --asr-model whisper_small input.wav
```
Exports transcript as part of the DoclingDocument; you can then export Markdown/HTML/Text/JSON.

---

## OCR Options & Strategies
- Engines: `easyocr`, `tesserocr`/`tesseract`, `ocrmac`, `rapidocr` (plus extensible via plugins).
- Language hints: `--ocr-lang eng,spa,ara` etc.
- Force OCR with `--force-ocr` if programmatic text is broken or missing.
- When quality issues persist: increase render DPI, try different OCR engine, or switch PDF backend (see next section).

---

## PDF Backends (Quality/Robustness vs Speed/Memory)
- **docling-parse (dlparse_v*)**: native high-quality PDF backend (qpdf-based). Best accuracy for complex PDFs, including tables.  
- **pypdfium2**: faster & lighter but can miss structure; a “safe fallback” if fonts/encodings cause issues.

CLI: `--pdf-backend dlparse_v4` (native) or `--pdf-backend pypdfium2` (fallback).

---

## Enrichment Features (Opt-in)
Add extra passes that operate on specific items:
- **Code understanding** (`--enrich-code` / `do_code_enrichment=True`)
- **Formula understanding** (`--enrich-formula` / `do_formula_enrichment=True`)
- **Picture classification** (`--enrich-picture-classes` / `do_picture_classification=True`)
- **Picture description** (`--enrich-picture-description`; supports local VLMs or remote APIs)

Example (Granite Vision for picture captions):
```python
from docling.datamodel.pipeline_options import granite_picture_description, PdfPipelineOptions
opts = PdfPipelineOptions()
opts.do_picture_description = True
opts.picture_description_options = granite_picture_description
```

---

## The `DoclingDocument` (Core Data Model)
A Pydantic model representing the full, structured document: pages, blocks, text, tables (with structure), figures (with captions), code, formulas, metadata, etc. It supports:
- **Export**: `export_to_markdown()`, `export_to_html()`, `export_to_text()`, `export_to_json()`, `export_to_doctags()`
- **Chunking**: hybrid and header-aware algorithms; integrate with vector stores.
- **Serialization**: lossless JSON for rehydration & downstream processing.

Docs: see **Architecture**, **DoclingDocument**, **Serialization**, **Chunking** in references below.

---

## Chunking & Serialization (for RAG)
- **Hybrid chunking** produces mixed-size segments for better retrieval.
- Header-aware chunking for Markdown export.
- Use **langchain-docling** or **llamaindex** integrations to load **Doc chunks** or MD directly.

LangChain example:
```python
%pip install langchain-docling langchain_milvus langchain-huggingface
from langchain_docling import DoclingLoader
from docling.chunking import HybridChunker

loader = DoclingLoader(file_path=["my.pdf"], export_type="DOC_CHUNKS", chunker=HybridChunker(tokenizer="sentence-transformers/all-MiniLM-L6-v2"))
docs = loader.load()
```

---

## Integrations (Highlights)
- **LangChain:** `langchain-docling` (`DoclingLoader`, `ExportType.DOC_CHUNKS|MARKDOWN`)
- **LlamaIndex:** `SimpleDirectoryReader` with Docling, custom chunkers
- **Haystack**, **txtai**, **Milvus**, **Weaviate**, **Azure AI Search**, **Qdrant** examples in the official docs.
- **spaCy**, **Prodigy**, **RHEL AI**, **NVIDIA** and more integrations are available.

---

## Serving Docling as an API (Docling Serve)
Run a local REST API + UI playground.
```bash
pip install "docling-serve[ui]"
docling-serve run --enable-ui
# or container:
podman run -p 5001:5001 -e DOCLING_SERVE_ENABLE_UI=1 quay.io/docling-project/docling-serve
```

**Key endpoints (v1):**
- `POST /v1/convert/source` with URLs or upload streams
- `GET /docs` (OpenAPI), `GET /ui` (playground)

Quick test:
```bash
curl -X POST 'http://localhost:5001/v1/convert/source'   -H 'accept: application/json' -H 'Content-Type: application/json'   -d '{"http_sources":[{"url":"https://arxiv.org/pdf/2501.17887"}]}'
```

**Images:** Published on GHCR & Quay (CPU & CUDA variants); ROCm build supported locally.

---

## Performance Tuning & Accelerators
- Set `--num-threads` for CPU parallelism.
- Choose **TableFormer** mode: `accurate` (default) vs `fast`.
- Disable non-essentials (pictures export, enrichments) to reduce latency.
- VLMs can run via **MLX** on Apple Silicon (M1/M2/M3) or **Transformers** on CPU/CUDA/MPS.
- For massive batches, use **docling-serve** with job queues or run multiple pods.

---

## Security & Data Governance
- Docling runs **fully local** by default; no data leaves your machine.
- When enabling **remote services** (e.g., VLM picture descriptions or remote VLM pipeline), your data will be sent to those endpoints—set `enable_remote_services=True` intentionally and route via private endpoints (vLLM/Ollama) when needed.
- Artifacts are cached locally (Hugging Face). Pin versions for reproducibility.

---

## Recipes by File Type

### PDF (born-digital, programmatic text)
1. Start with **Standard** pipeline (no OCR).
2. If tables look wrong, ensure `--table-mode accurate` and use `dlparse_v4` backend.
3. If text order is scrambled, use native backend; if font/encoding errors persist, try `--pdf-backend pypdfium2`.

### PDF (scanned or mixed)
1. `--ocr` (default) or `--force-ocr` for full override.
2. Choose engine & languages (`easyocr` or `tesseract`).
3. Consider the **VLM** pipeline for messy scans or handwritten notes.

### Office files (DOCX/XLSX/PPTX)
- Use **Standard** pipeline via CLI/Python; tables and slides export cleanly to MD/HTML/JSON.
- For PPTX, expect images exported as referenced/embedded as configured.

### Images (PNG/JPEG/TIFF/BMP/WEBP)
- Use Standard pipeline with OCR; or **VLM** pipeline for page-to-MD/HTML/DocTags.

### HTML/XHTML, Markdown, AsciiDoc
- Direct ingestion to DoclingDocument; often produces cleaner Markdown/HTML than original.

### CSV
- Use “Conversion of CSV files” example patterns; multi-format ingestion works in batches.

### XML (USPTO, JATS)
- Built-in schema helpers to normalize into DoclingDocument, then export to MD/HTML/JSON.

### Audio
- `--pipeline asr --asr-model whisper_*` variants; transcripts become part of the DoclingDocument.

---

## Troubleshooting (Field Notes)
- **Glyph/encoding issues, invisible text, RTL quirks**: try `--pdf-backend pypdfium2` or force OCR.
- **Tables mis-detected**: use `--table-mode accurate`, update to latest `docling-ibm-models`, ensure OCR language matches.
- **Performance**: reduce enrichments, switch TableFormer to `fast`, increase threads, or run VLM only on difficult pages.
- **Image exports too heavy**: use `--image-export-mode referenced` or `placeholder` for JSON/MD/HTML.
- **List of external plugins**: `--allow-external-plugins --show-external-plugins`.
- **Abort on first error**: `--abort-on-error` for strict batch jobs.
- **Logging**: `-v` (info), `-vv` (debug) in CLI.

---

## Version Snapshot (as of this note)
- **docling**: check latest (e.g., `v2.43.0` on 2025‑07‑28 at time of writing)
- **docling-core**: (e.g., `v2.44.1` on 2025‑07‑30)
- **docling-serve**: (e.g., `v1.1.0` on 2025‑07‑30)
- **docling-ibm-models**: (e.g., `v3.9.0` on 2025‑07‑23)

> Pin versions for reproducibility in production, and keep models/artifacts in a controlled cache or image layer.

---

## Ecosystem Map
- **docling**: main library (pip/CLI/Python API).
- **docling-core**: DoclingDocument types, serialization, chunking.
- **docling-parse**: native PDF backend (qpdf-based).
- **docling-serve**: REST API + UI; container images for CPU/CUDA.
- **docling-ibm-models**: TableFormer & Layout inference (and more).
- **docling-mcp**: Model Context Protocol tools to make Docling “agentic”.
- **docling-eval**: evaluation framework.
- **docling-workshops**: notebooks & tutorials.

---

## CLI Reference Cheat Sheet
```bash
docling [OPTIONS] source
  --from [docx|pptx|html|image|pdf|asciidoc|md|csv|xlsx|xml_uspto|xml_jats|json_docling|audio]
  --to [md|json|html|html_split_page|text|doctags]
  --pipeline [standard|vlm|asr]
  --vlm-model [smoldocling|granite_vision|granite_vision_ollama]
  --asr-model [whisper_tiny|whisper_small|whisper_medium|whisper_base|whisper_large|whisper_turbo]
  --ocr / --no-ocr
  --force-ocr / --no-force-ocr
  --ocr-engine [easyocr|tesserocr|tesseract|ocrmac|rapidocr]
  --ocr-lang "eng,spa,..."
  --pdf-backend [pypdfium2|dlparse_v1|dlparse_v2|dlparse_v4]
  --table-mode [fast|accurate]
  --enrich-code  --enrich-formula  --enrich-picture-classes  --enrich-picture-description
  --artifacts-path PATH
  --enable-remote-services / --no-enable-remote-services
  --allow-external-plugins / --show-external-plugins
  --document-timeout SECONDS
  --num-threads INT
  --device [auto|cpu|cuda|mps]
  -v  -vv
```

---

## Why Docling vs. Alternatives (Quick Rationale)
- **Quality**: advanced layout & table recovery out of the box; highly structured output.
- **Speed/Cost**: local execution, selective OCR, and fast backends lower TTS and compute costs.
- **Flexibility**: multiple pipelines; pluggable VLMs & remote endpoints; many integrations.
- **Open & Extensible**: MIT license; modular components; strong community.

---

## References & Further Reading
- Docling docs (features, usage, reference, examples): https://docling-project.github.io/docling/
- GitHub (main): https://github.com/docling-project/docling
- CLI reference: https://docling-project.github.io/docling/reference/cli/
- Supported formats & vision models: https://docling-project.github.io/docling/usage/supported_formats/  |  https://docling-project.github.io/docling/usage/vision_models/
- Enrichments: https://docling-project.github.io/docling/usage/enrichments/
- Technical report: https://arxiv.org/abs/2408.09869
- Docling Serve: https://github.com/docling-project/docling-serve
- Docling Core: https://github.com/docling-project/docling-core
- docling-parse: https://github.com/docling-project/docling-parse
- docling-ibm-models: https://github.com/docling-project/docling-ibm-models
- LangChain example: https://docling-project.github.io/docling/examples/rag_langchain/
- LlamaIndex example: https://docling-project.github.io/docling/examples/rag_llamaindex/

---

### Personal Notes
- For highly variable PDFs (legal filings, scans, multilingual): prefer native backend + OCR with correct languages; switch to VLM for pathological pages.
- For production: run `docling-serve` behind your gateway; pin component versions; monitor model caches and GPU availability.
- For governance: persist Docling JSON alongside your Markdown to enable deterministic re-exports and auditing.
