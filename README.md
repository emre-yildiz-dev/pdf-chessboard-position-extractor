# ChessDuel PDF FEN Extractor API 🎯♟️

A powerful FastAPI-based service for extracting chess positions (FEN codes) from PDF documents using computer vision, OCR, and pattern recognition.

## Features 🚀

- **Multi-Method Extraction**: Extracts chess positions from PDFs using:
  - Image-based board detection (Computer Vision)
  - Text-based FEN extraction (Regex patterns)
  - Chess notation parsing (PGN, Algebraic)
  - OCR for scanned documents

- **Advanced Processing**:
  - Async/background PDF processing
  - Multiple detection algorithms (Hough Transform, Corner Detection, Contour Analysis)
  - Chess piece classification using shape analysis
  - Position validation and FEN generation

- **RESTful API**:
  - Upload PDFs for processing
  - Track job status
  - Validate and manipulate FEN strings
  - Convert between notation formats

## Installation 📦

### Prerequisites

- Python 3.10+
- Tesseract OCR (optional, for OCR features)
- Redis (optional, for production deployment)

### Setup

1. Clone the repository:
```bash
cd /Users/emre/code/projects/chessduello/pyduel
```

2. Create virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
uv pip install -r requirements.txt
```

4. Configure environment:
```bash
cp .env.example .env
# Edit .env with your settings
```

5. Install Tesseract (for OCR):
```bash
# macOS
brew install tesseract

# Ubuntu/Debian
sudo apt-get install tesseract-ocr

# Windows
# Download from: https://github.com/UB-Mannheim/tesseract/wiki
```

## Running the Application 🏃‍♂️

### Development Mode

```bash
# Using FastAPI CLI
fastapi dev main.py

# Or using Uvicorn
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Access the API at: http://localhost:8000
API Documentation: http://localhost:8000/docs

### Production Mode

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

## API Endpoints 📡

### PDF Processing

**Upload PDF for extraction:**
```bash
POST /api/v1/pdf/upload
```

**Check job status:**
```bash
GET /api/v1/pdf/{job_id}/status
```

**Get extraction results:**
```bash
GET /api/v1/pdf/{job_id}/results
```

### FEN Operations

**Validate FEN:**
```bash
POST /api/v1/fen/validate
Body: {"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
```

**Convert notation to FEN:**
```bash
POST /api/v1/fen/convert
Body: {"notation": "e4 e5 Nf3", "format": "algebraic"}
```

**Analyze position:**
```bash
GET /api/v1/fen/analyze/{fen}
```

## Usage Example 💡

```python
import httpx
import asyncio

async def extract_chess_positions():
    async with httpx.AsyncClient() as client:
        # Upload PDF
        with open("chess_puzzles.pdf", "rb") as f:
            files = {"file": ("chess.pdf", f, "application/pdf")}
            response = await client.post(
                "http://localhost:8000/api/v1/pdf/upload",
                files=files
            )
        
        job_id = response.json()["job_id"]
        
        # Wait for processing
        while True:
            status = await client.get(f"http://localhost:8000/api/v1/pdf/{job_id}/status")
            if status.json()["status"] == "completed":
                break
            await asyncio.sleep(2)
        
        # Get results
        results = await client.get(f"http://localhost:8000/api/v1/pdf/{job_id}/results")
        positions = results.json()["positions"]
        
        for pos in positions:
            print(f"Page {pos['page_number']}: {pos['fen']}")

asyncio.run(extract_chess_positions())
```

## Architecture 🏗️

```
PDF Input → PDF Parser → 
    ├── Image Extraction → Board Detection → Piece Classification → FEN Generation
    └── Text Extraction → Pattern Matching → FEN Validation
                                ↓
                        Results Aggregation → API Response
```

## Testing 🧪

Run the test suite:
```bash
python test_api.py
```

Run with pytest:
```bash
pytest tests/
```

## Configuration ⚙️

Key configuration options in `.env`:

- `MAX_FILE_SIZE`: Maximum PDF file size (default: 50MB)
- `MAX_PAGES_PER_PDF`: Maximum pages to process (default: 100)
- `MIN_BOARD_SIZE`: Minimum chess board size in pixels (default: 200)
- `CONFIDENCE_THRESHOLD`: Minimum confidence for detection (default: 0.7)
- `USE_GPU`: Enable GPU acceleration for ML models (default: False)

## Docker Deployment 🐳

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Build and run:
```bash
docker build -t chessduel-fen-extractor .
docker run -p 8000:8000 chessduel-fen-extractor
```

## Contributing 🤝

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

## License 📄

MIT License - see LICENSE file for details

## Acknowledgments 🙏

- [python-chess](https://python-chess.readthedocs.io/) for chess logic
- [PyMuPDF](https://pymupdf.readthedocs.io/) for PDF processing
- [OpenCV](https://opencv.org/) for computer vision
- [FastAPI](https://fastapi.tiangolo.com/) for the web framework