#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Print with color
print_color() {
    echo -e "${2}${1}${NC}"
}

print_header() {
    echo ""
    print_color "========================================" "$MAGENTA"
    print_color "$1" "$MAGENTA"
    print_color "========================================" "$MAGENTA"
    echo ""
}

# Check prerequisites
check_prerequisites() {
    print_header "Checking Prerequisites"
    
    # Check Docker
    if command -v docker &> /dev/null; then
        print_color "✅ Docker is installed" "$GREEN"
    else
        print_color "❌ Docker is not installed. Please install Docker first." "$RED"
        exit 1
    fi
    
    # Check Docker Compose
    if command -v docker-compose &> /dev/null || docker compose version &> /dev/null; then
        print_color "✅ Docker Compose is installed" "$GREEN"
    else
        print_color "❌ Docker Compose is not installed. Please install Docker Compose first." "$RED"
        exit 1
    fi
    
    # Check Python
    if command -v python3 &> /dev/null; then
        print_color "✅ Python is installed" "$GREEN"
    else
        print_color "⚠️  Python is not installed. You'll need it for testing." "$YELLOW"
    fi
    
    # Check if example.pdf exists
    if [ -f "uploads/example.pdf" ]; then
        print_color "✅ example.pdf found in uploads/" "$GREEN"
    else
        print_color "⚠️  example.pdf not found in uploads/ - tests will be limited" "$YELLOW"
    fi
}

# Setup environment
setup_environment() {
    print_header "Setting Up Environment"
    
    # Create necessary directories
    print_color "Creating directories..." "$BLUE"
    mkdir -p uploads temp logs app/ml_models
    
    # Create .env file if it doesn't exist
    if [ ! -f ".env" ]; then
        print_color "Creating .env file..." "$BLUE"
        cp .env.example .env
        print_color "✅ .env file created" "$GREEN"
    else
        print_color "✅ .env file already exists" "$GREEN"
    fi
    
    # Set permissions
    chmod +x test_example_pdf.py test_api.py quickstart.sh
}

# Choose Docker Compose file
choose_compose_file() {
    print_header "Select Deployment Mode"
    
    echo "1) Development mode (minimal services - Redis only)"
    echo "2) Full mode (all services - Redis, MinIO, PostgreSQL, etc.)"
    echo ""
    read -p "Enter your choice (1 or 2): " choice
    
    case $choice in
        1)
            COMPOSE_FILE="docker-compose.dev.yml"
            print_color "Using development mode" "$CYAN"
            ;;
        2)
            COMPOSE_FILE="docker-compose.yml"
            print_color "Using full mode" "$CYAN"
            ;;
        *)
            print_color "Invalid choice. Using development mode." "$YELLOW"
            COMPOSE_FILE="docker-compose.dev.yml"
            ;;
    esac
}

# Start services
start_services() {
    print_header "Starting Docker Services"
    
    print_color "Building Docker images..." "$BLUE"
    docker-compose -f $COMPOSE_FILE build
    
    print_color "Starting services..." "$BLUE"
    docker-compose -f $COMPOSE_FILE up -d
    
    # Wait for services to be ready
    print_color "Waiting for services to be ready..." "$YELLOW"
    sleep 5
    
    # Check service status
    print_color "\nService Status:" "$CYAN"
    docker-compose -f $COMPOSE_FILE ps
    
    # Wait for API to be ready
    print_color "\nWaiting for API to be ready..." "$YELLOW"
    for i in {1..30}; do
        if curl -s http://localhost:8000/health > /dev/null 2>&1; then
            print_color "✅ API is ready!" "$GREEN"
            break
        fi
        echo -n "."
        sleep 1
    done
    echo ""
}

# Show service URLs
show_urls() {
    print_header "Service URLs"
    
    print_color "🚀 FastAPI Application: http://localhost:8000" "$GREEN"
    print_color "📚 API Documentation: http://localhost:8000/docs" "$GREEN"
    print_color "📊 Swagger UI: http://localhost:8000/docs" "$GREEN"
    
    if [ "$COMPOSE_FILE" == "docker-compose.yml" ]; then
        print_color "🌻 Celery Flower: http://localhost:5555" "$CYAN"
        print_color "💾 MinIO Console: http://localhost:9001" "$CYAN"
        print_color "   Username: minioadmin" "$YELLOW"
        print_color "   Password: minioadmin" "$YELLOW"
        print_color "🗄️  Adminer (DB): http://localhost:8080" "$CYAN"
        print_color "   System: PostgreSQL" "$YELLOW"
        print_color "   Server: postgres" "$YELLOW"
        print_color "   Username: chessduel" "$YELLOW"
        print_color "   Password: chessduel123" "$YELLOW"
    fi
}

# Run tests
run_tests() {
    print_header "Running Tests"
    
    # Install test dependencies
    if command -v python3 &> /dev/null; then
        print_color "Installing test dependencies..." "$BLUE"
        pip3 install httpx asyncio > /dev/null 2>&1
        
        # Check if example.pdf exists
        if [ -f "uploads/example.pdf" ]; then
            print_color "Running comprehensive tests with example.pdf..." "$BLUE"
            python3 test_example_pdf.py
        else
            print_color "Running basic API tests..." "$BLUE"
            python3 test_api.py
        fi
    else
        print_color "Python not installed. Skipping tests." "$YELLOW"
        print_color "You can test manually using the API documentation at http://localhost:8000/docs" "$CYAN"
    fi
}

# View logs
view_logs() {
    print_header "Service Logs (Last 50 lines)"
    docker-compose -f $COMPOSE_FILE logs --tail=50
}

# Stop services
stop_services() {
    print_header "Stopping Services"
    docker-compose -f $COMPOSE_FILE down
    print_color "✅ Services stopped" "$GREEN"
}

# Main menu
show_menu() {
    print_header "Chess PDF FEN Extractor - Setup & Test"
    
    echo "What would you like to do?"
    echo ""
    echo "1) Full setup and test (recommended for first run)"
    echo "2) Start services only"
    echo "3) Run tests only"
    echo "4) View logs"
    echo "5) Stop all services"
    echo "6) Clean up (stop and remove all containers/volumes)"
    echo "0) Exit"
    echo ""
    read -p "Enter your choice: " choice
    
    case $choice in
        1)
            check_prerequisites
            setup_environment
            choose_compose_file
            start_services
            show_urls
            run_tests
            ;;
        2)
            choose_compose_file
            start_services
            show_urls
            ;;
        3)
            run_tests
            ;;
        4)
            choose_compose_file
            view_logs
            ;;
        5)
            choose_compose_file
            stop_services
            ;;
        6)
            print_header "Cleaning Up"
            docker-compose -f docker-compose.yml down -v
            docker-compose -f docker-compose.dev.yml down -v
            print_color "✅ All containers and volumes removed" "$GREEN"
            ;;
        0)
            print_color "Goodbye!" "$CYAN"
            exit 0
            ;;
        *)
            print_color "Invalid choice. Please try again." "$RED"
            show_menu
            ;;
    esac
}

# Run the script
if [ "$1" == "quick" ]; then
    # Quick start for testing
    check_prerequisites
    setup_environment
    COMPOSE_FILE="docker-compose.dev.yml"
    start_services
    show_urls
    run_tests
else
    show_menu
fi