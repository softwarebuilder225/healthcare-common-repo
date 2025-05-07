# app/db/session.py
import os
import logging
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from common.db.config             import get_db_config, get_ssh_tunnel_config, GlobalCache
from common.utils.config_settings import get_settings

# Set up logging
logger = logging.getLogger(__name__)

# Global variables
_engine = None
_async_engine = None
_async_session_factory = None
_ssh_tunnel = None


def get_connection_url(config: Dict[str, str], is_async: bool = True, use_tunnel: bool = False) -> str:
    """Generate database connection URL"""
    global _ssh_tunnel
    
    dialect = "postgresql+asyncpg" if is_async else "postgresql"
    
    if use_tunnel:
        if _ssh_tunnel and _ssh_tunnel.is_active:
            # Use the actual local port that's being used by the tunnel
            host = "127.0.0.1"  # Use explicit IP instead of "localhost" 
            port = str(_ssh_tunnel.local_bind_port)
            logger.info(f"Using SSH tunnel connection on {host}:{port}")
        else:
            logger.warning("SSH tunnel requested but not active, using direct connection")
            host = config["host"]
            port = config["port"]
    else:
        host = config["host"]
        port = config["port"]
    
    return f"{dialect}://{config['username']}:{config['password']}@{host}:{port}/{config['database']}"


def setup_ssh_tunnel() -> Optional[Any]:
    """Set up SSH tunnel for local development"""
    global _ssh_tunnel
    
    # If tunnel exists but isn't active, clean it up
    if _ssh_tunnel is not None:
        if not _ssh_tunnel.is_active:
            logger.warning("Found inactive SSH tunnel, recreating...")
            try:
                _ssh_tunnel.stop()
            except:
                pass
            _ssh_tunnel = None
        else:
            logger.info(f"Using existing SSH tunnel on port {_ssh_tunnel.local_bind_port}")
            return _ssh_tunnel
    
    try:
        from sshtunnel import SSHTunnelForwarder
    except ImportError:
        logger.error("SSH tunnel package not available. Install with: pip install sshtunnel")
        return None
    
    try:
        # Get SSH tunnel configuration
        ssh_config = get_ssh_tunnel_config()
        
        if not ssh_config:
            logger.error("Failed to get SSH tunnel configuration")
            return None
        
        # Log SSH tunnel parameters (excluding sensitive info)
        logger.info(f"Setting up SSH tunnel to {ssh_config['remote_host']} via {ssh_config['ssh_host']}")
        
        # Verify SSH key permissions - SSH keys need to be protected
        import os
        try:
            os.chmod(ssh_config["ssh_key_path"], 0o600)
            logger.info(f"Set permissions on SSH key: {ssh_config['ssh_key_path']}")
        except Exception as e:
            logger.warning(f"Could not set permissions on SSH key: {e}")
        
        # Create SSH tunnel with improved parameters
        _ssh_tunnel = SSHTunnelForwarder(
            (ssh_config["ssh_host"], 22),
            ssh_username=ssh_config["ssh_username"],
            ssh_pkey=ssh_config["ssh_key_path"],
            remote_bind_address=(ssh_config["remote_host"], ssh_config["remote_port"]),
            local_bind_address=("127.0.0.1", int(ssh_config.get("local_port", 5433))),
            set_keepalive=10  # Add keepalive for connection stability
        )
        
        # Start SSH tunnel with timeout to catch hanging connections
        _ssh_tunnel.start()
        
        if not _ssh_tunnel.is_active:
            logger.error("SSH tunnel failed to start")
            return None
        
        logger.info(f"SSH tunnel established on port {_ssh_tunnel.local_bind_port}")
        return _ssh_tunnel
    
    except Exception as e:
        logger.error(f"Failed to set up SSH tunnel: {str(e)}", exc_info=True)
        return None


def init_db_engine() -> None:
    """Initialize database engines for async connections"""
    global _engine, _async_engine, _async_session_factory
    
    # Only initialize if engines don't exist
    if _async_engine is not None and _async_session_factory is not None:
        return
    
    # Use settings instead of direct environment variables
    settings = get_settings()
    
    # Determine if we need to use SSH tunnel
    use_tunnel = settings.USE_SSH_TUNNEL
    if use_tunnel:
        logger.info("Using SSH tunnel for database connection")
        setup_ssh_tunnel()
    
    # Get database configuration
    db_config = get_db_config()
    
    try:
        # Create asynchronous engine with production-optimized settings
        async_url = get_connection_url(db_config, is_async=True, use_tunnel=use_tunnel)
        _async_engine = create_async_engine(
            async_url,
            **GlobalCache.DB_POOL_CONFIG,
            echo=False
        )
        
        # Create session factory
        _async_session_factory = sessionmaker(
            class_=AsyncSession,
            autocommit=False,
            autoflush=False,
            bind=_async_engine,
            expire_on_commit=False
        )
        
        logger.info("Database engine and session factory initialized successfully")
    
    except Exception as e:
        logger.error(f"Failed to initialize database engine: {str(e)}")
        raise


async def get_async_db() -> AsyncSession:
    """Get asynchronous database session for FastAPI dependency injection"""
    # Initialize database engine if not already initialized
    if _async_engine is None or _async_session_factory is None:
        init_db_engine()
    
    # Create async database session
    db = _async_session_factory()
    try:
        yield db
    finally:
        await db.close()


@asynccontextmanager
async def get_async_session():
    """
    Async context manager to get a database session
    
    Example usage:
    async with get_async_session() as session:
        result = await session.execute(query)
        await session.commit()
    """
    # Initialize database engine if not already initialized
    if _async_engine is None or _async_session_factory is None:
        init_db_engine()
    
    # Create async database session
    session = _async_session_factory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


def close_ssh_tunnel() -> None:
    """Close SSH tunnel if active"""
    global _ssh_tunnel
    
    if _ssh_tunnel is not None and _ssh_tunnel.is_active:
        try:
            _ssh_tunnel.stop()
            _ssh_tunnel = None
            logger.info("SSH tunnel closed successfully")
        except Exception as e:
            logger.error(f"Failed to close SSH tunnel: {str(e)}")


async def dispose_engines() -> None:
    """Dispose database engines"""
    global _engine, _async_engine, _async_session_factory
    
    try:
        # Dispose asynchronous engine
        if _async_engine is not None:
            await _async_engine.dispose()
            _async_engine = None
        
        # Reset session factory
        _async_session_factory = None
        
        logger.info("Database engine disposed successfully")
    
    except Exception as e:
        logger.error(f"Failed to dispose database engine: {str(e)}")