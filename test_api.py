#!/usr/bin/env python3
"""
Test script for the Chess PDF FEN Extractor API
"""

import asyncio
import httpx
import time
from pathlib import Path


BASE_URL = "http://localhost:8000/api/v1"


async def test_fen_validation():
    """Test FEN validation endpoint"""
    print("\n=== Testing FEN Validation ===")
    
    async with httpx.AsyncClient() as client:
        # Valid FEN
        response = await client.post(
            f"{BASE_URL}/fen/validate",
            json={"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
        )
        print(f"Valid FEN Response: {response.json()}")
        
        # Invalid FEN
        response = await client.post(
            f"{BASE_URL}/fen/validate",
            json={"fen": "invalid-fen-string"}
        )
        print(f"Invalid FEN Response: {response.json()}")


async def test_pdf_upload():
    """Test PDF upload and processing"""
    print("\n=== Testing PDF Upload ===")
    
    # Create a sample PDF path (you need to provide an actual PDF)
    pdf_path = Path("sample_chess.pdf")
    
    if not pdf_path.exists():
        print(f"Please provide a sample PDF file at: {pdf_path}")
        return None
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Upload PDF
        with open(pdf_path, "rb") as f:
            files = {"file": (pdf_path.name, f, "application/pdf")}
            response = await client.post(
                f"{BASE_URL}/pdf/upload",
                files=files,
                params={
                    "extract_images": True,
                    "extract_text": True,
                    "min_confidence": 0.6
                }
            )
        
        if response.status_code != 200:
            print(f"Upload failed: {response.text}")
            return None
        
        upload_result = response.json()
        job_id = upload_result["job_id"]
        print(f"Upload successful. Job ID: {job_id}")
        
        # Poll for results
        print("Processing PDF...")
        while True:
            response = await client.get(f"{BASE_URL}/pdf/{job_id}/status")
            status = response.json()
            
            print(f"Status: {status['status']}, Progress: {status.get('progress', 0)}%")
            
            if status["status"] == "completed":
                break
            elif status["status"] == "failed":
                print(f"Processing failed: {status.get('errors', [])}")
                return None
            
            await asyncio.sleep(2)
        
        # Get results
        response = await client.get(f"{BASE_URL}/pdf/{job_id}/results")
        results = response.json()
        
        print(f"\n=== Results ===")
        print(f"Total pages: {results['total_pages']}")
        print(f"Positions found: {results['positions_found']}")
        print(f"Processing time: {results['processing_time']:.2f}s")
        
        if results["positions"]:
            print("\nExtracted positions:")
            for i, pos in enumerate(results["positions"][:5], 1):
                print(f"{i}. Page {pos['page_number']}: {pos['fen']}")
                print(f"   Confidence: {pos['confidence']:.2f}, Type: {pos['position_type']}")
        
        return job_id


async def test_notation_conversion():
    """Test notation to FEN conversion"""
    print("\n=== Testing Notation Conversion ===")
    
    async with httpx.AsyncClient() as client:
        # Convert algebraic notation
        response = await client.post(
            f"{BASE_URL}/fen/convert",
            json={
                "notation": "e4 e5 Nf3 Nc6 Bb5",
                "format": "algebraic"
            }
        )
        result = response.json()
        print(f"Algebraic notation conversion:")
        print(f"  Final FEN: {result['final_position']}")
        print(f"  Total positions: {len(result['positions'])}")


async def test_position_analysis():
    """Test position analysis"""
    print("\n=== Testing Position Analysis ===")
    
    fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
    fen_url = fen.replace("/", "_")  # URL encode
    
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/fen/analyze/{fen_url}")
        analysis = response.json()
        
        print(f"Position after 1.e4:")
        print(f"  Turn: {analysis['turn']}")
        print(f"  Material: {analysis['evaluation']['material']}")
        print(f"  Legal moves: {analysis['evaluation']['legal_moves_count']}")


async def main():
    """Run all tests"""
    print("=" * 50)
    print("Chess PDF FEN Extractor API Test Suite")
    print("=" * 50)
    
    # Test FEN validation
    await test_fen_validation()
    
    # Test notation conversion
    await test_notation_conversion()
    
    # Test position analysis  
    await test_position_analysis()
    
    # Test PDF upload (if sample PDF exists)
    # await test_pdf_upload()
    
    print("\n" + "=" * 50)
    print("Tests completed!")


if __name__ == "__main__":
    asyncio.run(main())