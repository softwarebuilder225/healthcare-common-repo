# app/db/lifecycle.py
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from common.db.session import init_db_engine, dispose_engines, close_ssh_tunnel

# Set up logging
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI database connections
    """
    # Startup: Initialize database connection
    try:
        logger.info("Initializing database connection")
        init_db_engine()
        logger.info("Database connection initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database connection: {str(e)}")
    
    # Yield control to FastAPI
    yield
    
    # Shutdown: Clean up database resources
    try:
        logger.info("Cleaning up database resources")
        dispose_engines()
        close_ssh_tunnel()
        logger.info("Database resources cleaned up successfully")
    except Exception as e:
        logger.error(f"Error during database cleanup: {str(e)}")