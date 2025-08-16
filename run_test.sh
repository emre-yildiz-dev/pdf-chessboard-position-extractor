#!/bin/bash

echo "🎯 Chess PDF FEN Extractor - Test Runner"
echo "========================================"
echo ""
echo "Your example.pdf is ready at: uploads/example.pdf (926KB)"
echo ""
echo "Choose how to run the test:"
echo ""
echo "1) Docker Development Mode (Recommended - includes Redis)"
echo "2) Local Python Mode (Requires Redis to be installed)"
echo "3) Full Docker Mode (All services - Redis, MinIO, PostgreSQL)"
echo ""
read -p "Enter your choice (1-3): " choice

case $choice in
    1)
        echo ""
        echo "🐳 Starting Docker Development Mode..."
        echo "--------------------------------------"
        
        # Start services
        docker-compose -f docker-compose.dev.yml up -d --build
        
        echo ""
        echo "⏳ Waiting for services to start (15 seconds)..."
        sleep 15
        
        echo ""
        echo "🧪 Running quick test with example.pdf..."
        echo ""
        python3 quick_test.py
        
        echo ""
        echo "📚 API Documentation: http://localhost:8000/docs"
        echo ""
        echo "To stop services: docker-compose -f docker-compose.dev.yml down"
        ;;
        
    2)
        echo ""
        echo "🐍 Starting Local Python Mode..."
        echo "--------------------------------"
        
        # Check if Redis is running
        if ! redis-cli ping > /dev/null 2>&1; then
            echo "⚠️  Redis is not running. Starting Redis..."
            redis-server --daemonize yes
            sleep 2
        fi
        
        echo "✅ Redis is running"
        
        # Install dependencies
        echo "📦 Installing dependencies..."
        pip install -q -r requirements-minimal.txt
        
        # Start the API in background
        echo "🚀 Starting API server..."
        uvicorn main:app --host 0.0.0.0 --port 8000 --reload > api.log 2>&1 &
        API_PID=$!
        
        echo "⏳ Waiting for API to start (10 seconds)..."
        sleep 10
        
        echo ""
        echo "🧪 Running quick test with example.pdf..."
        echo ""
        python3 quick_test.py
        
        echo ""
        echo "📚 API Documentation: http://localhost:8000/docs"
        echo ""
        echo "To stop the API: kill $API_PID"
        echo "API logs are in: api.log"
        ;;
        
    3)
        echo ""
        echo "🚀 Starting Full Docker Mode..."
        echo "--------------------------------"
        
        # Start all services
        docker-compose up -d --build
        
        echo ""
        echo "⏳ Waiting for all services to start (20 seconds)..."
        sleep 20
        
        echo ""
        echo "🧪 Running comprehensive test with example.pdf..."
        echo ""
        python3 test_example_pdf.py
        
        echo ""
        echo "📚 Service URLs:"
        echo "  • API Docs: http://localhost:8000/docs"
        echo "  • Celery Flower: http://localhost:5555"
        echo "  • MinIO Console: http://localhost:9001 (minioadmin/minioadmin)"
        echo "  • Adminer: http://localhost:8080"
        echo ""
        echo "To stop services: docker-compose down"
        ;;
        
    *)
        echo "Invalid choice. Please run the script again."
        exit 1
        ;;
esac