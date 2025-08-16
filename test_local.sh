#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🎯 Chess PDF FEN Extractor - Local Test (No Docker)${NC}"
echo "=================================================="
echo ""

# Check if virtual environment is activated
if [[ "$VIRTUAL_ENV" == "" ]]; then
    echo -e "${YELLOW}⚠️  Virtual environment not activated${NC}"
    
    # Try to activate it
    if [ -f ".venv/bin/activate" ]; then
        echo -e "${BLUE}Activating .venv...${NC}"
        source .venv/bin/activate
    elif [ -f "venv/bin/activate" ]; then
        echo -e "${BLUE}Activating venv...${NC}"
        source venv/bin/activate
    else
        echo -e "${YELLOW}Creating new virtual environment...${NC}"
        python3 -m venv .venv
        source .venv/bin/activate
    fi
fi

echo -e "${GREEN}✅ Virtual environment active: $VIRTUAL_ENV${NC}"
echo ""

# Install minimal requirements
echo -e "${BLUE}📦 Installing dependencies...${NC}"
pip install -q --upgrade pip
pip install -q -r requirements-minimal.txt
pip install -q httpx

echo -e "${GREEN}✅ Dependencies installed${NC}"
echo ""

# Check if Redis is available (optional for basic testing)
if command -v redis-cli &> /dev/null; then
    if redis-cli ping > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Redis is running (optional)${NC}"
    else
        echo -e "${YELLOW}⚠️  Redis not running - starting Redis...${NC}"
        redis-server --daemonize yes
        sleep 2
    fi
else
    echo -e "${YELLOW}ℹ️  Redis not installed - running without cache${NC}"
    export ENABLE_CACHE=False
fi

echo ""

# Create necessary directories
mkdir -p uploads temp logs app/ml_models

# Start the API
echo -e "${BLUE}🚀 Starting API server...${NC}"

# Kill any existing process on port 8000
lsof -ti:8000 | xargs kill -9 2>/dev/null

# Start API in background
export ENABLE_CACHE=${ENABLE_CACHE:-True}
export DEBUG=True
export LOG_LEVEL=INFO

uvicorn main:app --host 0.0.0.0 --port 8000 --reload > api.log 2>&1 &
API_PID=$!

echo -e "${YELLOW}⏳ Waiting for API to start (10 seconds)...${NC}"

# Wait for API to be ready
for i in {1..10}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "\n${GREEN}✅ API is ready!${NC}"
        break
    fi
    echo -n "."
    sleep 1
done

echo ""
echo -e "${BLUE}📚 API Documentation: http://localhost:8000/docs${NC}"
echo ""

# Run the test
echo -e "${BLUE}🧪 Running test with example.pdf...${NC}"
echo "=================================================="
python3 quick_test.py

echo ""
echo "=================================================="
echo -e "${GREEN}Test completed!${NC}"
echo ""
echo -e "${YELLOW}ℹ️  API is still running (PID: $API_PID)${NC}"
echo -e "${YELLOW}   To stop it: kill $API_PID${NC}"
echo -e "${YELLOW}   View logs: tail -f api.log${NC}"
echo ""
echo -e "${BLUE}📚 Try the interactive API at: http://localhost:8000/docs${NC}"