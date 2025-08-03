#!/usr/bin/env python3
"""
Test script for doc-ingestor-mcp server
"""

import asyncio
import json
import logging
import sys
from pathlib import Path

from doc_ingestor_mcp.server import DocIngestorMCPServer
from doc_ingestor_mcp.config import load_config


async def test_basic_conversion():
    """Test basic document conversion"""
    print("🧪 Testing basic document conversion...")
    
    try:
        config = load_config("config.yaml")
        server = DocIngestorMCPServer(config)
        
        # Test with a public PDF
        result = await server._handle_convert_document({
            "source": "https://arxiv.org/pdf/2408.09869",
            "pipeline": "standard"
        })
        
        print(f"✅ Basic conversion successful!")
        print(f"   Output length: {len(result[0].text)} characters")
        print(f"   First 200 chars: {result[0].text[:200]}...")
        return True
        
    except Exception as e:
        print(f"❌ Basic conversion failed: {e}")
        return False


async def test_list_formats():
    """Test listing supported formats"""
    print("\n🧪 Testing supported formats listing...")
    
    try:
        config = load_config("config.yaml") 
        server = DocIngestorMCPServer(config)
        
        result = await server._handle_list_supported_formats({})
        formats = json.loads(result[0].text)
        
        print(f"✅ Formats listing successful!")
        print(f"   Input formats: {len(formats['input_formats'])} types")
        print(f"   Pipelines: {formats['pipelines']}")
        return True
        
    except Exception as e:
        print(f"❌ Formats listing failed: {e}")
        return False


async def test_queue_status():
    """Test queue status"""
    print("\n🧪 Testing queue status...")
    
    try:
        config = load_config("config.yaml")
        server = DocIngestorMCPServer(config)
        
        result = await server._handle_get_queue_status({})
        status = json.loads(result[0].text)
        
        print(f"✅ Queue status successful!")
        print(f"   Queue info: {status}")
        return True
        
    except Exception as e:
        print(f"❌ Queue status failed: {e}")
        return False


async def test_local_file():
    """Test local file conversion if available"""
    print("\n🧪 Testing local file conversion...")
    
    # Look for any PDF files in current directory
    pdf_files = list(Path(".").glob("*.pdf"))
    
    if not pdf_files:
        print("⏭️  No local PDF files found, skipping local file test")
        return True
    
    try:
        config = load_config("config.yaml")
        server = DocIngestorMCPServer(config)
        
        test_file = str(pdf_files[0])
        result = await server._handle_convert_document({
            "source": test_file,
            "pipeline": "standard"
        })
        
        print(f"✅ Local file conversion successful!")
        print(f"   File: {test_file}")
        print(f"   Output length: {len(result[0].text)} characters")
        return True
        
    except Exception as e:
        print(f"❌ Local file conversion failed: {e}")
        return False


async def test_advanced_options():
    """Test advanced conversion options"""
    print("\n🧪 Testing advanced conversion options...")
    
    try:
        config = load_config("config.yaml")
        server = DocIngestorMCPServer(config)
        
        result = await server._handle_convert_document_advanced({
            "source": "https://arxiv.org/pdf/2408.09869",
            "pipeline": "standard",
            "table_mode": "accurate",
            "pdf_backend": "dlparse_v4"
        })
        
        print(f"✅ Advanced conversion successful!")
        print(f"   Output length: {len(result[0].text)} characters")
        return True
        
    except Exception as e:
        print(f"❌ Advanced conversion failed: {e}")
        return False


async def run_all_tests():
    """Run all tests"""
    print("🚀 Starting doc-ingestor-mcp tests\n")
    
    # Setup logging to see detailed output
    logging.basicConfig(level=logging.INFO)
    
    tests = [
        test_list_formats,
        test_queue_status, 
        test_basic_conversion,
        test_local_file,
        test_advanced_options,
    ]
    
    results = []
    for test in tests:
        try:
            result = await test()
            results.append(result)
        except Exception as e:
            print(f"❌ Test {test.__name__} crashed: {e}")
            results.append(False)
    
    # Summary
    passed = sum(results)
    total = len(results)
    
    print(f"\n📊 Test Results: {passed}/{total} passed")
    
    if passed == total:
        print("🎉 All tests passed!")
        return 0
    else:
        print("⚠️  Some tests failed - check dependencies and configuration")
        return 1


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(run_all_tests())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n⚡ Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test runner crashed: {e}")
        sys.exit(1)