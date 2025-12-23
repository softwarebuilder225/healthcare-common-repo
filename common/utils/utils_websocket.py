"""
Application-level WebSocket utilities for managing real-time connections.

This module provides:
1. WebSocket connection management (ConnectionManager)
2. Database session management for WebSocket handlers (2 simple patterns)

Quick Start:

# 1. Connect a WebSocket
connection_id = await websocket_manager.connect(websocket, token)

# 2. Most common: Handle a WebSocket request with DB access (⭐ Use this 90% of the time)
async def generate_report(form, db):
    result = await db.execute(query)
    return {"data": result}

async def handler(form, connection_id):
    await handle_websocket_db_request(connection_id, generate_report, form)

# 3. Advanced: Manual control over multiple DB operations
async def handler_complex(form, connection_id):
    async with get_websocket_db_session(connection_id) as db:
        result = await db.execute(query)
        await websocket_manager.send_message(connection_id, Message(...))
"""
import logging
import json
import uuid
from typing import Dict, Optional, Any, Callable
from dataclasses import dataclass, asdict
from functools import wraps
from contextlib import asynccontextmanager
from fastapi import WebSocket

from common.auth.dependencies import decode_token

logger = logging.getLogger(__name__)


@dataclass
class Message:
    """Standard message format for WebSocket communication"""
    type: str
    message: str


def generate_connection_id(org_id: Optional[int] = None, user_id: Optional[int] = None) -> str:
    """
    Generate a deterministic connection ID from user/org information.
    
    This ensures that the same user gets the same connection ID across page refreshes,
    allowing for graceful reconnection without orphaned connections.
    
    Priority:
    1. ws-{org_id}-{user_id} (when both available)
    2. ws-{user_id} (when only user_id available)
    3. ws-unauth-{random} (when neither available - handled by caller)
    
    Args:
        org_id: Optional organization ID
        user_id: Optional user ID
        
    Returns:
        Deterministic connection ID string
    """
    if org_id and user_id:
        return f"ws-{org_id}-{user_id}"
    elif user_id:
        return f"ws-{user_id}"
    else:
        return None


class ConnectionManager:
    """
    Centralized WebSocket connection manager for the application.
    
    Features:
    - Deterministic connection IDs for graceful reconnection
    - Automatic cleanup of stale connections on reconnect
    - Dead connection detection and removal
    - Handshake protocol for client synchronization
    
    Usage:
        manager = ConnectionManager()
        await manager.connect(websocket, "ws-123-456")
        await manager.send_message("ws-123-456", Message(type="info", message="Hello"))
        manager.disconnect("ws-123-456")
    """
    
    def __init__(self):
        # Map of connection_id -> WebSocket instance
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, kitsa_access_token: Optional[str] = None) -> str:
        """
        Connect a websocket and generate a deterministic connection ID from the access token.
        If the connection_id already exists, replace the old websocket (user refreshed page)
        and close the previous socket gracefully.

        Allows clients to persist a connection_id (localStorage/cookie) and reuse it
        after refresh without leaking server-side connections.
        
        Args:
            websocket: The WebSocket instance to connect
            kitsa_access_token: Optional JWT access token for user identification
            
        Returns:
            The generated connection_id string
        """
        try:
            # Generate deterministic connection_id from access token
            connection_id = None
            if kitsa_access_token:
                try:
                    token_user = decode_token(kitsa_access_token)
                    org_id = token_user.get('active_org_id') if token_user else None
                    user_id = token_user.get('sub') if token_user else None
                    connection_id = generate_connection_id(org_id=org_id, user_id=user_id)
                except Exception as token_err:
                    logger.warning(f"Failed to decode token for connection ID generation: {token_err}")
            
            # Fallback to random ID if token parsing failed or no token provided
            if not connection_id:
                connection_id = f"ws-unauth-{uuid.uuid4().hex}"
            
            await websocket.accept()

            if connection_id in self.active_connections:
                old_ws = self.active_connections[connection_id]
                try:
                    await old_ws.close(code=1000)
                    logger.info(f"Closed previous WebSocket for reconnection: {connection_id}")
                except Exception as close_err:
                    logger.warning(f"Failed closing previous WebSocket for {connection_id}: {close_err}")
                logger.info(f"Replacing existing WebSocket with new instance for connection_id={connection_id}")
            else:
                logger.info(f"New WebSocket connection established: {connection_id}")

            self.active_connections[connection_id] = websocket

            # Handshake so client knows definitive connection_id (persist it client-side)
            try:
                await websocket.send_text(json.dumps({"type": "handshake", "connection_id": connection_id}))
            except Exception as handshake_err:
                logger.warning(f"Failed sending handshake for {connection_id}: {handshake_err}")
            
            return connection_id
            
        except Exception as e:
            logger.error(f"Error connecting WebSocket: {e}")
            raise

    def disconnect(self, connection_id: str):
        """
        Disconnect a WebSocket connection.
        
        Args:
            connection_id: The connection identifier to disconnect
        """
        try:
            if connection_id in self.active_connections:
                del self.active_connections[connection_id]

            logger.info(f"WebSocket disconnected: {connection_id}")
        except Exception as e:
            logger.error(f"Error disconnecting WebSocket {connection_id}: {e}")

    async def send_message(self, connection_id: str, message: Message):
        """
        Send message to a specific connection.
        
        Args:
            connection_id: Target connection identifier
            message: Message object to send
        """
        if connection_id in self.active_connections:
            try:
                await self.active_connections[connection_id].send_text(json.dumps(asdict(message)))
            except Exception as e:
                logger.error(f"Error sending message to {connection_id}: {e} for message: {message}")
                # Remove dead connection
                await self._remove_dead_connection(connection_id)

    async def broadcast(self, message: Message, exclude: Optional[str] = None):
        """
        Broadcast a message to all active connections.
        
        Args:
            message: Message to broadcast
            exclude: Optional connection_id to exclude from broadcast
        """
        dead_connections = []
        for connection_id, websocket in self.active_connections.items():
            if connection_id == exclude:
                continue
            try:
                await websocket.send_text(json.dumps(asdict(message)))
            except Exception as e:
                logger.error(f"Error broadcasting to {connection_id}: {e}")
                dead_connections.append(connection_id)
        
        # Clean up dead connections
        for connection_id in dead_connections:
            await self._remove_dead_connection(connection_id)

    async def _remove_dead_connection(self, connection_id: str):
        """
        Remove a dead connection from tracking.
        
        Args:
            connection_id: The connection identifier to remove
        """
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
            logger.info(f"Removed dead connection: {connection_id}")

    def get_connection_count(self) -> int:
        """Get the number of active connections."""
        return len(self.active_connections)

    def is_connected(self, connection_id: str) -> bool:
        """Check if a connection ID is currently connected."""
        return connection_id in self.active_connections


# Global singleton instance for application-wide use
websocket_manager = ConnectionManager()


# ============================================================================
# DATABASE SESSION MANAGEMENT FOR WEBSOCKET HANDLERS
# ============================================================================

async def handle_websocket_db_request(
    connection_id: str,
    operation: Callable,
    form: Any,
    success_message_type: str = 'data'
) -> Any:
    """
    Handle a WebSocket request that needs database access.
    ⭐ USE THIS for 90% of WebSocket handlers.
    
    Automatically handles:
    - Status messages (processing → complete)
    - Database session creation and cleanup
    - Error handling and error messages to client
    - Sending result back to client
    
    Args:
        connection_id: WebSocket connection ID
        operation: Your async function that takes (form, db) and returns result dict
        form: Your request data (form/model)
        success_message_type: Message type for result (default: 'data')
    
    Returns:
        Result from your operation
    
    Example:
        # 1. Define your operation function
        async def generate_split(form, db):
            result = await db.execute(query)
            return {"status": "success", "data": result}
        
        # 2. Use in your WebSocket handler
        async def handler_split(form, connection_id):
            await handle_websocket_db_request(
                connection_id=connection_id,
                operation=generate_split,
                form=form
            )
        
        # 3. Call from WebSocket route
        asyncio.create_task(handler_split(form, connection_id))
    """
    await websocket_manager.send_message(
        connection_id, 
        Message(type='status', message='processing')
    )
    
    try:
        from common.db.session import get_async_session
        
        async with get_async_session() as db:
            # Execute your operation
            result = await operation(form, db)
            
            # Send result to client
            await websocket_manager.send_message(
                connection_id,
                Message(type=success_message_type, message=json.dumps(result))
            )
            
            return result
            
    except Exception as e:
        logger.error(f"WebSocket DB operation failed: {str(e)}", exc_info=True)
        await websocket_manager.send_message(
            connection_id,
            Message(type='error', message=f"Operation failed: {str(e)}")
        )
        raise
    finally:
        await websocket_manager.send_message(
            connection_id, 
            Message(type='status', message='complete')
        )


@asynccontextmanager
async def get_websocket_db_session(connection_id: str, send_error_on_exception: bool = True):
    """
    Get a database session for WebSocket handler with automatic cleanup.
    USE THIS when you need manual control over status messages and multiple DB operations.
    
    Provides:
    - Fresh DB session
    - Automatic cleanup (commit/rollback)
    - Optional error messages to client
    
    Args:
        connection_id: WebSocket connection ID
        send_error_on_exception: If True, automatically send errors to client
    
    Example:
        async def handler_complex(form, connection_id):
            # You control the status messages
            await websocket_manager.send_message(
                connection_id, 
                Message(type='status', message='starting')
            )
            
            async with get_websocket_db_session(connection_id) as db:
                # Do multiple DB operations
                result1 = await db.execute(query1)
                
                await websocket_manager.send_message(
                    connection_id,
                    Message(type='progress', message='Step 1 complete')
                )
                
                result2 = await db.execute(query2)
                
                # Send result
                await websocket_manager.send_message(
                    connection_id,
                    Message(type='data', message=json.dumps(result2))
                )
            
            # Session auto-commits and closes here
            await websocket_manager.send_message(
                connection_id, 
                Message(type='status', message='complete')
            )
    """
    try:
        from common.db.session import get_async_session
        
        async with get_async_session() as db:
            yield db
    except Exception as e:
        logger.error(f"WebSocket DB session error: {str(e)}", exc_info=True)
        if send_error_on_exception:
            await websocket_manager.send_message(
                connection_id,
                Message(type='error', message=f"Database operation failed: {str(e)}")
            )
        raise
