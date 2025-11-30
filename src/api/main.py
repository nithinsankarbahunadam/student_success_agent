"""
FastAPI main application for Student Success CoPilot API.

Provides REST endpoints for:
    - Session management
    - Mission submission
    - Task management
    - Metrics retrieval
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging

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
async def root():
    """Root endpoint."""
    return {
        "service": "Student Success CoPilot API",
        "version": "0.1.0",
        "status": "running",
    }

@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}

