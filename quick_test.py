#!/usr/bin/env python3
"""
Quick test to verify the API is working with example.pdf
Run this after starting the services.
"""

import asyncio
import httpx
from pathlib import Path
import sys
import time

async def quick_test():
    """Quick test of the PDF extraction API"""
    
    # Configuration
    API_URL = "http://localhost:8000"
    PDF_FILE = Path("uploads/example.pdf")
    
    print("🎯 Chess PDF FEN Extractor - Quick Test")
    print("=" * 50)
    
    # Check if PDF exists
    if not PDF_FILE.exists():
        print(f"❌ Error: {PDF_FILE} not found!")
        print("Please ensure example.pdf is in the uploads directory")
        return False
    
    print(f"✅ Found PDF: {PDF_FILE} ({PDF_FILE.stat().st_size / 1024:.1f} KB)")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Check API health
        print("\n1️⃣  Checking API health...")
        try:
            response = await client.get(f"{API_URL}/health")
            if response.status_code == 200:
                print("   ✅ API is healthy")
            else:
                print(f"   ❌ API health check failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"   ❌ Cannot connect to API: {e}")
            print("\n   Please ensure the API is running:")
            print("   docker-compose -f docker-compose.dev.yml up -d")
            print("   OR")
            print("   uvicorn main:app --reload")
            return False
        
        # 2. Upload PDF
        print("\n2️⃣  Uploading PDF for processing...")
        try:
            with open(PDF_FILE, "rb") as f:
                files = {"file": (PDF_FILE.name, f, "application/pdf")}
                response = await client.post(
                    f"{API_URL}/api/v1/pdf/upload",
                    files=files,
                    params={
                        "extract_images": True,
                        "extract_text": True,
                        "min_confidence": 0.5
                    }
                )
            
            if response.status_code != 200:
                print(f"   ❌ Upload failed: {response.text}")
                return False
            
            job_id = response.json()["job_id"]
            print(f"   ✅ Upload successful! Job ID: {job_id}")
            
        except Exception as e:
            print(f"   ❌ Upload error: {e}")
            return False
        
        # 3. Wait for processing
        print("\n3️⃣  Processing PDF...")
        start_time = time.time()
        
        while True:
            try:
                response = await client.get(f"{API_URL}/api/v1/pdf/{job_id}/status")
                status = response.json()
                
                print(f"   ⏳ Status: {status['status']} | Progress: {status.get('progress', 0)}%", end='\r')
                
                if status["status"] == "completed":
                    print(f"\n   ✅ Processing completed in {time.time() - start_time:.1f}s")
                    break
                elif status["status"] == "failed":
                    print(f"\n   ❌ Processing failed: {status.get('errors', [])}")
                    return False
                
                await asyncio.sleep(1)
                
            except Exception as e:
                print(f"\n   ❌ Status check error: {e}")
                return False
        
        # 4. Get results
        print("\n4️⃣  Fetching results...")
        try:
            response = await client.get(f"{API_URL}/api/v1/pdf/{job_id}/results")
            results = response.json()
            
            print(f"   ✅ Results retrieved successfully!")
            print(f"\n📊 RESULTS SUMMARY:")
            print(f"   • Total pages: {results['total_pages']}")
            print(f"   • Positions found: {results['positions_found']}")
            print(f"   • Processing time: {results['processing_time']:.2f}s")
            
            if results["positions"]:
                print(f"\n♟️  SAMPLE POSITIONS (showing first 3):")
                for i, pos in enumerate(results["positions"][:3], 1):
                    print(f"\n   Position {i}:")
                    print(f"   • Page: {pos['page_number']}")
                    print(f"   • Type: {pos['position_type']}")
                    print(f"   • Confidence: {pos['confidence']:.1%}")
                    print(f"   • FEN: {pos['fen'][:50]}...")
                
                if results['positions_found'] > 3:
                    print(f"\n   ... and {results['positions_found'] - 3} more positions")
            
            # 5. Test FEN validation with first position
            if results["positions"]:
                print("\n5️⃣  Testing FEN validation...")
                first_fen = results["positions"][0]["fen"]
                
                response = await client.post(
                    f"{API_URL}/api/v1/fen/validate",
                    json={"fen": first_fen}
                )
                
                if response.status_code == 200:
                    validation = response.json()
                    if validation["valid"]:
                        print(f"   ✅ First FEN is valid!")
                        print(f"   • Legal moves: {len(validation['legal_moves'])}")
                        print(f"   • Is check: {validation['is_check']}")
                    else:
                        print(f"   ⚠️  First FEN validation failed: {validation.get('error')}")
            
            print("\n" + "=" * 50)
            print("✨ Quick test completed successfully!")
            print("\n📚 For more detailed testing, run:")
            print("   python test_example_pdf.py")
            print("\n🔗 API Documentation available at:")
            print(f"   {API_URL}/docs")
            
            return True
            
        except Exception as e:
            print(f"   ❌ Error getting results: {e}")
            return False

async def main():
    success = await quick_test()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
        sys.exit(1)