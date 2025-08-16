#!/usr/bin/env python3
"""
Comprehensive test suite for the Chess PDF FEN Extractor API
Tests with the example.pdf file
"""

import asyncio
import httpx
import time
import json
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import sys


# Configuration
BASE_URL = "http://localhost:8000/api/v1"
PDF_PATH = Path("uploads/example.pdf")
TIMEOUT = httpx.Timeout(30.0, read=60.0)


class ChessPDFTester:
    """Comprehensive test suite for Chess PDF API"""
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=TIMEOUT)
        self.results = {
            "start_time": datetime.now().isoformat(),
            "tests_passed": 0,
            "tests_failed": 0,
            "test_results": []
        }
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    def log(self, message: str, level: str = "INFO"):
        """Log messages with formatting"""
        colors = {
            "INFO": "\033[94m",  # Blue
            "SUCCESS": "\033[92m",  # Green
            "WARNING": "\033[93m",  # Yellow
            "ERROR": "\033[91m",  # Red
            "HEADER": "\033[95m",  # Magenta
        }
        reset = "\033[0m"
        
        prefix = {
            "INFO": "ℹ️ ",
            "SUCCESS": "✅",
            "WARNING": "⚠️ ",
            "ERROR": "❌",
            "HEADER": "🔬",
        }
        
        print(f"{colors.get(level, '')}{prefix.get(level, '')} {message}{reset}")
    
    async def test_health_check(self) -> bool:
        """Test if API is running"""
        self.log("Testing API health check...", "HEADER")
        
        try:
            response = await self.client.get(f"{BASE_URL.replace('/api/v1', '')}/health")
            if response.status_code == 200:
                data = response.json()
                self.log(f"API is healthy: {data['service']} v{data['version']}", "SUCCESS")
                return True
            else:
                self.log(f"Health check failed: {response.status_code}", "ERROR")
                return False
        except Exception as e:
            self.log(f"Cannot connect to API: {e}", "ERROR")
            return False
    
    async def test_pdf_upload(self) -> Optional[str]:
        """Test PDF upload with example.pdf"""
        self.log("Testing PDF upload with example.pdf...", "HEADER")
        
        if not PDF_PATH.exists():
            self.log(f"PDF file not found: {PDF_PATH}", "ERROR")
            return None
        
        file_size = PDF_PATH.stat().st_size / 1024
        self.log(f"Uploading file: {PDF_PATH.name} ({file_size:.1f} KB)", "INFO")
        
        try:
            with open(PDF_PATH, "rb") as f:
                files = {"file": (PDF_PATH.name, f, "application/pdf")}
                
                # Test with different extraction options
                params = {
                    "extract_images": True,
                    "extract_text": True,
                    "extract_notation": True,
                    "min_confidence": 0.5,
                    "use_ocr": True,
                    "use_ml_detection": True,
                    "max_pages": 10
                }
                
                response = await self.client.post(
                    f"{BASE_URL}/pdf/upload",
                    files=files,
                    params=params
                )
            
            if response.status_code == 200:
                data = response.json()
                job_id = data["job_id"]
                self.log(f"Upload successful! Job ID: {job_id}", "SUCCESS")
                self.log(f"Filename: {data['filename']}", "INFO")
                return job_id
            else:
                self.log(f"Upload failed: {response.text}", "ERROR")
                return None
                
        except Exception as e:
            self.log(f"Upload error: {e}", "ERROR")
            return None
    
    async def test_job_status(self, job_id: str) -> Dict:
        """Monitor job status until completion"""
        self.log(f"Monitoring job status: {job_id}", "HEADER")
        
        start_time = time.time()
        last_progress = -1
        
        while True:
            try:
                response = await self.client.get(f"{BASE_URL}/pdf/{job_id}/status")
                
                if response.status_code == 200:
                    status = response.json()
                    current_progress = status.get("progress", 0)
                    
                    # Only log if progress changed
                    if current_progress != last_progress:
                        self.log(
                            f"Status: {status['status']} | "
                            f"Progress: {current_progress}% | "
                            f"Positions found: {status.get('positions_found', 0)}",
                            "INFO"
                        )
                        last_progress = current_progress
                    
                    if status["status"] == "completed":
                        elapsed = time.time() - start_time
                        self.log(f"Processing completed in {elapsed:.2f} seconds", "SUCCESS")
                        return status
                    
                    elif status["status"] == "failed":
                        self.log(f"Processing failed: {status.get('errors', [])}", "ERROR")
                        return status
                    
                else:
                    self.log(f"Status check failed: {response.status_code}", "ERROR")
                    return {}
                
            except Exception as e:
                self.log(f"Status check error: {e}", "ERROR")
                return {}
            
            await asyncio.sleep(1)
    
    async def test_get_results(self, job_id: str) -> Optional[Dict]:
        """Get and analyze extraction results"""
        self.log(f"Fetching extraction results for job: {job_id}", "HEADER")
        
        try:
            response = await self.client.get(f"{BASE_URL}/pdf/{job_id}/results")
            
            if response.status_code == 200:
                results = response.json()
                
                self.log("=" * 60, "INFO")
                self.log("EXTRACTION RESULTS SUMMARY", "HEADER")
                self.log("=" * 60, "INFO")
                
                self.log(f"📄 Filename: {results['filename']}", "INFO")
                self.log(f"📑 Total pages: {results['total_pages']}", "INFO")
                self.log(f"♟️  Positions found: {results['positions_found']}", "SUCCESS")
                self.log(f"⏱️  Processing time: {results['processing_time']:.2f}s", "INFO")
                
                if results.get("errors"):
                    self.log(f"⚠️  Errors: {len(results['errors'])}", "WARNING")
                    for error in results["errors"][:3]:
                        self.log(f"   - {error}", "WARNING")
                
                if results["positions"]:
                    self.log("\n" + "=" * 60, "INFO")
                    self.log("EXTRACTED CHESS POSITIONS", "HEADER")
                    self.log("=" * 60, "INFO")
                    
                    # Group positions by type
                    by_type = {}
                    for pos in results["positions"]:
                        pos_type = pos["position_type"]
                        if pos_type not in by_type:
                            by_type[pos_type] = []
                        by_type[pos_type].append(pos)
                    
                    # Display positions by type
                    for pos_type, positions in by_type.items():
                        self.log(f"\n{pos_type.upper()} positions ({len(positions)}):", "INFO")
                        
                        for i, pos in enumerate(positions[:5], 1):
                            self.log(f"\n  Position {i}:", "INFO")
                            self.log(f"    Page: {pos['page_number']}", "INFO")
                            self.log(f"    FEN: {pos['fen']}", "SUCCESS")
                            self.log(f"    Confidence: {pos['confidence']:.2%}", "INFO")
                            
                            if pos.get("bbox"):
                                self.log(f"    Bounding box: {pos['bbox']}", "INFO")
                        
                        if len(positions) > 5:
                            self.log(f"    ... and {len(positions) - 5} more", "INFO")
                
                return results
            
            else:
                self.log(f"Failed to get results: {response.text}", "ERROR")
                return None
                
        except Exception as e:
            self.log(f"Error getting results: {e}", "ERROR")
            return None
    
    async def test_fen_validation(self, fen_list: List[str]) -> int:
        """Validate extracted FEN strings"""
        self.log("\nValidating extracted FEN strings...", "HEADER")
        
        valid_count = 0
        
        for i, fen in enumerate(fen_list[:10], 1):  # Test first 10
            try:
                response = await self.client.post(
                    f"{BASE_URL}/fen/validate",
                    json={"fen": fen}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    
                    if data["valid"]:
                        valid_count += 1
                        self.log(f"  FEN {i}: ✅ Valid", "SUCCESS")
                        
                        # Show additional info for first few
                        if i <= 3:
                            self.log(f"    Is check: {data['is_check']}", "INFO")
                            self.log(f"    Is checkmate: {data['is_checkmate']}", "INFO")
                            self.log(f"    Legal moves: {len(data['legal_moves'])}", "INFO")
                    else:
                        self.log(f"  FEN {i}: ❌ Invalid - {data.get('error', 'Unknown error')}", "ERROR")
                        
            except Exception as e:
                self.log(f"  FEN {i}: Error validating - {e}", "ERROR")
        
        self.log(f"\nValidation complete: {valid_count}/{min(10, len(fen_list))} FENs are valid", 
                "SUCCESS" if valid_count > 0 else "WARNING")
        
        return valid_count
    
    async def test_position_analysis(self, fen: str):
        """Analyze a chess position"""
        self.log("\nAnalyzing chess position...", "HEADER")
        
        try:
            fen_url = fen.replace("/", "_")
            response = await self.client.get(f"{BASE_URL}/fen/analyze/{fen_url}")
            
            if response.status_code == 200:
                analysis = response.json()
                
                self.log("Position Analysis:", "INFO")
                self.log(f"  Turn: {analysis['turn']}", "INFO")
                self.log(f"  Castling rights: {analysis['castling_rights']}", "INFO")
                
                if analysis.get("evaluation"):
                    eval_data = analysis["evaluation"]
                    self.log(f"  Material (W/B): {eval_data['material']['white']}/{eval_data['material']['black']}", "INFO")
                    self.log(f"  Is check: {eval_data['is_check']}", "INFO")
                    self.log(f"  Is game over: {eval_data['is_game_over']}", "INFO")
                    self.log(f"  Legal moves: {eval_data['legal_moves_count']}", "INFO")
                
                return analysis
            else:
                self.log(f"Analysis failed: {response.text}", "ERROR")
                return None
                
        except Exception as e:
            self.log(f"Error analyzing position: {e}", "ERROR")
            return None
    
    async def test_notation_conversion(self):
        """Test notation to FEN conversion"""
        self.log("\nTesting notation conversion...", "HEADER")
        
        test_cases = [
            {
                "notation": "1.e4 e5 2.Nf3 Nc6 3.Bb5",
                "format": "algebraic",
                "description": "Ruy Lopez opening"
            },
            {
                "notation": "1.d4 Nf6 2.c4 g6",
                "format": "algebraic",
                "description": "King's Indian Defense"
            }
        ]
        
        for test in test_cases:
            try:
                response = await self.client.post(
                    f"{BASE_URL}/fen/convert",
                    json={
                        "notation": test["notation"],
                        "format": test["format"]
                    }
                )
                
                if response.status_code == 200:
                    data = response.json()
                    self.log(f"  {test['description']}: ✅", "SUCCESS")
                    self.log(f"    Moves: {test['notation']}", "INFO")
                    self.log(f"    Final FEN: {data['final_position']}", "INFO")
                    self.log(f"    Total positions: {len(data['positions'])}", "INFO")
                else:
                    self.log(f"  {test['description']}: ❌ Failed", "ERROR")
                    
            except Exception as e:
                self.log(f"  {test['description']}: Error - {e}", "ERROR")
    
    async def run_all_tests(self):
        """Run complete test suite"""
        self.log("\n" + "=" * 60, "INFO")
        self.log("CHESS PDF FEN EXTRACTOR - COMPREHENSIVE TEST SUITE", "HEADER")
        self.log("=" * 60, "INFO")
        self.log(f"Testing with: {PDF_PATH}", "INFO")
        self.log(f"API endpoint: {BASE_URL}", "INFO")
        self.log("=" * 60 + "\n", "INFO")
        
        # Test 1: Health check
        if not await self.test_health_check():
            self.log("API is not running. Please start the server first.", "ERROR")
            return
        
        # Test 2: Upload PDF
        job_id = await self.test_pdf_upload()
        if not job_id:
            self.log("PDF upload failed. Cannot continue tests.", "ERROR")
            return
        
        # Test 3: Monitor job status
        status = await self.test_job_status(job_id)
        if status.get("status") != "completed":
            self.log("Job processing failed. Cannot continue tests.", "ERROR")
            return
        
        # Test 4: Get extraction results
        results = await self.test_get_results(job_id)
        if not results:
            self.log("Failed to get results. Cannot continue tests.", "ERROR")
            return
        
        # Test 5: Validate extracted FENs
        if results.get("positions"):
            fen_list = [pos["fen"] for pos in results["positions"] if pos.get("fen")]
            if fen_list:
                await self.test_fen_validation(fen_list)
                
                # Test 6: Analyze first position
                if fen_list:
                    await self.test_position_analysis(fen_list[0])
        
        # Test 7: Test notation conversion
        await self.test_notation_conversion()
        
        # Final summary
        self.log("\n" + "=" * 60, "INFO")
        self.log("TEST SUITE COMPLETE", "HEADER")
        self.log("=" * 60, "INFO")
        
        if results and results.get("positions"):
            self.log(f"✅ Successfully extracted {len(results['positions'])} chess positions from PDF!", "SUCCESS")
            
            # Save results to file
            output_file = Path("test_results.json")
            with open(output_file, "w") as f:
                json.dump(results, f, indent=2)
            self.log(f"📁 Results saved to: {output_file}", "INFO")
        else:
            self.log("⚠️  No positions extracted from PDF", "WARNING")


async def main():
    """Main test runner"""
    async with ChessPDFTester() as tester:
        try:
            await tester.run_all_tests()
        except KeyboardInterrupt:
            tester.log("\nTests interrupted by user", "WARNING")
        except Exception as e:
            tester.log(f"\nUnexpected error: {e}", "ERROR")
            raise


if __name__ == "__main__":
    # Check if PDF exists
    if not PDF_PATH.exists():
        print(f"❌ Error: PDF file not found at {PDF_PATH}")
        print("Please ensure the example.pdf file is in the uploads directory")
        sys.exit(1)
    
    # Run tests
    asyncio.run(main())