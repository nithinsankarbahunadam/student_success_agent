"""
FastAPI main application for Student Success CoPilot API.

Provides REST endpoints for:
    - Session management
    - Mission submission
    - Task management
    - Metrics retrieval
"""

from typing import Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..observability import setup_logger, get_logger
from .routes import router

# Set up logging
setup_logger()
logger = get_logger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Student Success CoPilot API",
    description="Multi-Agent Study & Wellness Coach API",
    version="0.1.0",
)

# Add CORS middleware
# TODO: In production, replace "*" with specific allowed origins for security
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router, prefix="/api/v1")

@app.get("/")
async def root() -> Dict[str, str]:
    """
    Root endpoint providing API information.
    
    Returns:
        Dictionary with service name, version, and status
    """
    return {
        "service": "Student Success CoPilot API",
        "version": "0.1.0",
        "status": "running",
    }

@app.get("/health")
async def health() -> Dict[str, str]:
    """
    Health check endpoint for monitoring and load balancers.
    
    Returns:
        Dictionary with health status
    """
    return {"status": "healthy"}

