# common/db/multi_db_session.py
import logging
from typing import Optional, Dict, Any, Literal
from contextlib import asynccontextmanager

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from common.db.config import get_parameter_value, get_secret_value, GlobalCache, get_ssh_tunnel_config
from common.utils.config_settings import get_settings

# Set up logging
logger = logging.getLogger(__name__)

# Database type literal for type safety
DBType = Literal["website", "portal"]

# Global variables for multi-database support
_engines: Dict[str, Any] = {}  # Stores engines by db_type
_session_factories: Dict[str, Any] = {}  # Stores session factories by db_type
_ssh_tunnels: Dict[str, Any] = {}  # Stores SSH tunnels by db_type


def get_multi_db_connection_url(
    db_type: DBType, 
    is_async: bool = True, 
    use_tunnel: bool = False
) -> str:
    """Generate database connection URL for specific database type"""
    settings = get_settings()
    
    # Get database configuration for specific type
    secret_arn = get_parameter_value(
        f'/{settings.PROJECT_NAME}/{settings.STAGE}/{db_type}/cdk/rds_pgdb/secret_arn'
    )
    secret = get_secret_value(secret_arn)
    proxy_endpoint = get_parameter_value(
        f'/{settings.PROJECT_NAME}/{settings.STAGE}/{db_type}/cdk/rds_pgdb/proxy_endpoint'
    )
    
    dialect = "postgresql+asyncpg" if is_async else "postgresql"
    
    if use_tunnel:
        tunnel = _ssh_tunnels.get(db_type)
        if tunnel and tunnel.is_active:
            host = "127.0.0.1"
            port = str(tunnel.local_bind_port)
            logger.info(f"Using SSH tunnel for {db_type} on {host}:{port}")
        else:
            logger.warning(f"SSH tunnel for {db_type} not active, using direct connection")
            host = proxy_endpoint
            port = "5432"
    else:
        host = proxy_endpoint
        port = "5432"
    
    # Build base URL
    base_url = f"{dialect}://{secret['username']}:{secret['password']}@{host}:{port}/{secret['dbname']}"
    
    # Add SSL parameters for RDS Proxy (only when not using SSH tunnel)
    if not use_tunnel:
        if is_async:
            # asyncpg: 'require' enforces TLS - connection fails if TLS unavailable
            base_url += "?ssl=require"
        else:
            # psycopg2: 'require' enforces TLS - connection fails if TLS unavailable
            base_url += "?sslmode=require"
        logger.debug(f"Added SSL/TLS parameters for {db_type} RDS Proxy connection")
    
    return base_url


def setup_ssh_tunnel_for_db(db_type: DBType) -> Optional[Any]:
    """Set up SSH tunnel for specific database type"""
    global _ssh_tunnels
    
    # Check if tunnel already exists and is active
    if db_type in _ssh_tunnels:
        tunnel = _ssh_tunnels[db_type]
        if tunnel.is_active:
            logger.info(f"Using existing SSH tunnel for {db_type} on port {tunnel.local_bind_port}")
            return tunnel
        else:
            logger.warning(f"Found inactive SSH tunnel for {db_type}, recreating...")
            try:
                tunnel.stop()
            except:
                pass
            del _ssh_tunnels[db_type]
    
    try:
        from sshtunnel import SSHTunnelForwarder
    except ImportError:
        logger.error("SSH tunnel package not available. Install with: pip install sshtunnel")
        return None
    
    try:
        settings = get_settings()
        
        # Get SSH configuration (common for all databases)
        ssh_key_id = get_parameter_value(
            f'/{settings.PROJECT_NAME}/{settings.STAGE}/cdk/kitsa_pre_cicd_infra/bastion_ec2_key_id'
        )
        ssh_key_contents = get_parameter_value(
            f'/ec2/keypair/{ssh_key_id}', 
            with_decryption=True
        )
        ssh_host = get_parameter_value(
            f'/{settings.PROJECT_NAME}/{settings.STAGE}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name'
        )
        ssh_username = get_parameter_value(
            f'/{settings.PROJECT_NAME}/{settings.STAGE}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username'
        )
        
        # Get database-specific proxy endpoint
        proxy_endpoint = get_parameter_value(
            f'/{settings.PROJECT_NAME}/{settings.STAGE}/{db_type}/cdk/rds_pgdb/proxy_endpoint'
        )
        
        # Write SSH key to temp file
        import tempfile
        import platform
        import os
        
        temp_key_file = tempfile.NamedTemporaryFile(mode='w', suffix='.pem', delete=False)
        temp_key_file.write(ssh_key_contents)
        temp_key_file.close()
        
        if platform.system() != 'Windows':
            os.chmod(temp_key_file.name, 0o600)
        
        logger.info(f"Setting up SSH tunnel for {db_type} database via {ssh_host}...")
        
        # Create SSH tunnel
        tunnel = SSHTunnelForwarder(
            (ssh_host, 22),
            ssh_username=ssh_username,
            ssh_pkey=temp_key_file.name,
            remote_bind_address=(proxy_endpoint, 5432),
            local_bind_address=('127.0.0.1', 0),
            set_keepalive=10
        )
        
        tunnel.start()
        _ssh_tunnels[db_type] = tunnel
        
        logger.info(f"SSH tunnel for {db_type} established on localhost:{tunnel.local_bind_port}")
        return tunnel
    
    except Exception as e:
        logger.error(f"Failed to set up SSH tunnel for {db_type}: {str(e)}", exc_info=True)
        return None


def init_multi_db_engine(db_type: DBType) -> None:
    """Initialize database engine for specific database type"""
    global _engines, _session_factories
    
    # Check if already initialized
    engine_key = f"{db_type}_async"
    if engine_key in _engines and engine_key in _session_factories:
        return
    
    settings = get_settings()
    
    # Set up SSH tunnel if needed
    use_tunnel = settings.USE_SSH_TUNNEL
    if use_tunnel:
        logger.info(f"Using SSH tunnel for {db_type} database connection")
        setup_ssh_tunnel_for_db(db_type)
    
    try:
        # Create asynchronous engine
        async_url = get_multi_db_connection_url(db_type, is_async=True, use_tunnel=use_tunnel)
        engine = create_async_engine(
            async_url,
            **GlobalCache.DB_POOL_CONFIG,
            echo=False
        )
        
        # Create session factory
        session_factory = sessionmaker(
            class_=AsyncSession,
            autocommit=False,
            autoflush=False,
            bind=engine,
            expire_on_commit=False
        )
        
        _engines[engine_key] = engine
        _session_factories[engine_key] = session_factory
        
        logger.info(f"Database engine for {db_type} initialized successfully")
    
    except Exception as e:
        logger.error(f"Failed to initialize {db_type} database engine: {str(e)}")
        raise


async def get_multi_db(db_type: DBType) -> AsyncSession:
    """
    Get asynchronous database session for specific database type.
    Use this for FastAPI dependency injection.
    
    Example:
        from fastapi import Depends
        from common.db.multi_db_session import get_multi_db, DBType
        
        async def get_website_db():
            async for session in get_multi_db("website"):
                yield session
        
        @app.get("/users")
        async def get_users(db: AsyncSession = Depends(get_website_db)):
            ...
    """
    # Initialize engine if not already initialized
    engine_key = f"{db_type}_async"
    if engine_key not in _engines or engine_key not in _session_factories:
        init_multi_db_engine(db_type)
    
    # Create database session
    db = _session_factories[engine_key]()
    try:
        yield db
        if db.in_transaction():
            await db.commit()
    except Exception:
        if db.in_transaction():
            await db.rollback()
        raise
    finally:
        await db.close()


@asynccontextmanager
async def get_multi_db_session(db_type: DBType):
    """
    Async context manager to get a database session for specific database type.
    
    Example usage:
        from common.db.multi_db_session import get_multi_db_session
        
        async with get_multi_db_session("website") as session:
            result = await session.execute(query)
            await session.commit()
    """
    # Initialize engine if not already initialized
    engine_key = f"{db_type}_async"
    if engine_key not in _engines or engine_key not in _session_factories:
        init_multi_db_engine(db_type)
    
    # Create database session
    session = _session_factories[engine_key]()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


def close_all_ssh_tunnels() -> None:
    """Close all SSH tunnels"""
    global _ssh_tunnels
    
    for db_type, tunnel in _ssh_tunnels.items():
        if tunnel and tunnel.is_active:
            try:
                tunnel.stop()
                logger.info(f"SSH tunnel for {db_type} closed successfully")
            except Exception as e:
                logger.error(f"Failed to close SSH tunnel for {db_type}: {str(e)}")
    
    _ssh_tunnels.clear()


async def dispose_all_engines() -> None:
    """Dispose all database engines"""
    global _engines, _session_factories
    
    try:
        for engine_key, engine in _engines.items():
            await engine.dispose()
            logger.info(f"Engine {engine_key} disposed successfully")
        
        _engines.clear()
        _session_factories.clear()
        
        logger.info("All database engines disposed successfully")
    
    except Exception as e:
        logger.error(f"Failed to dispose database engines: {str(e)}")
