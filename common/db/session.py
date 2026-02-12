# app/db/session.py
import os
import logging
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager, contextmanager

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, Session

from common.db.config             import get_db_config, get_ssh_tunnel_config, GlobalCache
from common.utils.config_settings import get_settings

# Set up logging
logger = logging.getLogger(__name__)

# Global variables for async
_async_engine = None
_async_session_factory = None

# Global variables for sync
_sync_engine = None
_sync_session_factory = None

# Global SSH tunnel (shared between sync and async)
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
    
    # Build base URL
    base_url = f"{dialect}://{config['username']}:{config['password']}@{host}:{port}/{config['database']}"
    
    # Add SSL parameters for RDS Proxy (only when not using SSH tunnel)
    if not use_tunnel:
        if is_async:
            # asyncpg: 'require' enforces TLS - connection fails if TLS unavailable
            base_url += "?ssl=require"
        else:
            # psycopg2: 'require' enforces TLS - connection fails if TLS unavailable
            base_url += "?sslmode=require"
        logger.debug("Added SSL/TLS parameters for RDS Proxy connection")
    
    return base_url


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
            local_bind_address=("127.0.0.1", 0),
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


# =============================================================================
# ASYNC DATABASE FUNCTIONS
# =============================================================================

def init_db_engine(force_renew: bool = False) -> None:
    """Initialize database engines for async connections"""
    global _async_engine, _async_session_factory
    
    # Only initialize if engines don't exist
    if not force_renew and _async_engine is not None and _async_session_factory is not None:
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
        # Commit any pending transactions
        if db.in_transaction():
            await db.commit()
    except Exception:
        # Rollback on error
        if db.in_transaction():
            await db.rollback()
        raise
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


@asynccontextmanager
async def get_fresh_async_session():
    """
    Async context manager to get a database session
    
    Example usage:
    async with get_fresh_async_session() as session:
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
    except Exception as ex:
        raise ex
    else:
        await session.close()


# =============================================================================
# SYNC DATABASE FUNCTIONS
# =============================================================================

def init_sync_db_engine() -> None:
    """Initialize database engines for synchronous connections"""
    global _sync_engine, _sync_session_factory
    
    # Only initialize if engines don't exist
    if _sync_engine is not None and _sync_session_factory is not None:
        return
    
    # Use settings instead of direct environment variables
    settings = get_settings()
    
    # Determine if we need to use SSH tunnel
    use_tunnel = settings.USE_SSH_TUNNEL
    if use_tunnel:
        logger.info("Using SSH tunnel for synchronous database connection")
        setup_ssh_tunnel()
    
    # Get database configuration
    db_config = get_db_config()
    
    try:
        # Create synchronous engine with production-optimized settings
        sync_url = get_connection_url(db_config, is_async=False, use_tunnel=use_tunnel)
        _sync_engine = create_engine(
            sync_url,
            pool_size=GlobalCache.DB_POOL_CONFIG['pool_size'],
            max_overflow=GlobalCache.DB_POOL_CONFIG['max_overflow'],
            pool_timeout=GlobalCache.DB_POOL_CONFIG['pool_timeout'],
            pool_recycle=GlobalCache.DB_POOL_CONFIG['pool_recycle'],
            pool_pre_ping=GlobalCache.DB_POOL_CONFIG['pool_pre_ping'],
            echo=False
        )
        
        # Create session factory
        _sync_session_factory = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=_sync_engine
        )
        
        logger.info("Synchronous database engine and session factory initialized successfully")
    
    except Exception as e:
        logger.error(f"Failed to initialize synchronous database engine: {str(e)}")
        raise


def get_sync_db_connection():
    """Get synchronous database connection"""
    # Initialize database engine if not already initialized
    if _sync_engine is None:
        init_sync_db_engine()
    
    return _sync_engine.connect()


def get_sync_connection_url() -> str:
    """Get synchronous database connection URL"""
    # Use settings instead of direct environment variables
    settings = get_settings()
    
    # Determine if we need to use SSH tunnel
    use_tunnel = settings.USE_SSH_TUNNEL
    if use_tunnel:
        setup_ssh_tunnel()
    
    # Get database configuration
    db_config = get_db_config()
    
    # Get connection URL
    return get_connection_url(db_config, is_async=False, use_tunnel=use_tunnel)


@contextmanager
def get_sync_session():
    """
    Synchronous context manager to get a database session
    
    Example usage:
    with get_sync_session() as session:
        result = session.execute(query)
        session.commit()
    """
    # Initialize database engine if not already initialized
    if _sync_engine is None or _sync_session_factory is None:
        init_sync_db_engine()
    
    # Create synchronous database session
    session = _sync_session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# =============================================================================
# CLEANUP FUNCTIONS (SHARED)
# =============================================================================

def clear_db_cache() -> None:
    """Clear database cache to force reconnection with new environment variables"""
    global _async_engine, _async_session_factory, _sync_engine, _sync_session_factory, _ssh_tunnel
    
    try:
        # Close and clear async engine
        if _async_engine is not None:
            try:
                # Use sync dispose for cleanup
                _async_engine.sync_engine.dispose()
            except:
                pass
            _async_engine = None
        
        # Close and clear sync engine
        if _sync_engine is not None:
            _sync_engine.dispose()
            _sync_engine = None
        
        # Clear session factories
        _async_session_factory = None
        _sync_session_factory = None
        
        # Close SSH tunnel
        if _ssh_tunnel is not None:
            if _ssh_tunnel.is_active:
                try:
                    _ssh_tunnel.stop()
                except:
                    pass
            _ssh_tunnel = None
        
        logger.info("Database cache cleared successfully")
    
    except Exception as e:
        logger.warning(f"Error while clearing database cache: {str(e)}")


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
    global _async_engine, _async_session_factory, _sync_engine, _sync_session_factory
    
    try:
        # Dispose asynchronous engine
        if _async_engine is not None:
            await _async_engine.dispose()
            _async_engine = None
        
        # Dispose synchronous engine
        if _sync_engine is not None:
            _sync_engine.dispose()
            _sync_engine = None
        
        # Reset session factories
        _async_session_factory = None
        _sync_session_factory = None
        
        logger.info("Database engines disposed successfully")
    
    except Exception as e:
        logger.error(f"Failed to dispose database engines: {str(e)}")