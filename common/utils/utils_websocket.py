"""
Application-level WebSocket utilities for managing real-time connections.

This module provides a centralized WebSocket connection manager that can be used
across the entire application for consistent connection handling, reconnection logic,
and message broadcasting.
"""
import logging
import json
import uuid
from typing import Dict, Optional
from dataclasses import dataclass, asdict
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
