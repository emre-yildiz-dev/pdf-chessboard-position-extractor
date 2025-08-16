# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PyDuel is a FastAPI-based web application project. The codebase is currently minimal with basic API endpoints.

## Development Commands

### Environment Setup
```bash
# Activate virtual environment
source .venv/bin/activate

# Install dependencies using uv
uv pip install -r requirements.txt
```

### Running the Application
```bash
# Run with FastAPI CLI (recommended)
fastapi dev main.py

# Or run with uvicorn
uvicorn main:app --reload

# Access API at http://localhost:8000
# API documentation at http://localhost:8000/docs
```

## Code Architecture

The project follows a simple monolithic structure:
- `main.py` - Contains the FastAPI application instance and all route definitions
- Routes use FastAPI's dependency injection and type hints for request/response handling
- Current endpoints: root (`/`) and items endpoint (`/items/{item_id}`)

## Important Notes

1. **Package Manager**: Project uses uv for Python package management
2. **No Testing Setup**: No test framework or test files exist yet
3. **No Code Quality Tools**: No linting, formatting, or type checking configured

## When Adding New Features

- Follow FastAPI patterns with type hints and Pydantic models for data validation
- Place new routes in main.py (until project grows to need separate modules)
- Use async functions for endpoints when beneficial
- Include proper error handling with HTTPException