#!/bin/bash

echo "🎯 ChessDuel PDF FEN Extractor - Quick Start"
echo "==========================================="

# Check Python version
python_version=$(python3 --version 2>&1 | grep -oE '[0-9]+\.[0-9]+')
required_version="3.10"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then 
    echo "❌ Python 3.10+ is required. Current version: $python_version"
    exit 1
fi

echo "✅ Python version: $python_version"

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
echo "🔄 Activating virtual environment..."
source .venv/bin/activate

# Install minimal requirements
echo "📥 Installing minimal dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements-minimal.txt

# Create necessary directories
echo "📁 Creating required directories..."
mkdir -p uploads temp app/ml_models logs

# Create .env if it doesn't exist
if [ ! -f ".env" ]; then
    echo "⚙️ Creating .env file..."
    cp .env.example .env
fi

echo ""
echo "✨ Setup complete!"
echo ""
echo "To start the server, run:"
echo "  source .venv/bin/activate"
echo "  fastapi dev main.py"
echo ""
echo "Or use uvicorn:"
echo "  uvicorn main:app --reload"
echo ""
echo "📚 API Documentation will be available at:"
echo "  http://localhost:8000/docs"
echo ""
echo "🧪 To test the API:"
echo "  python test_api.py"