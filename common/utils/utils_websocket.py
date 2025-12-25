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
import asyncio
from typing import Dict, Optional, Any, Callable
from functools import wraps
from contextlib import asynccontextmanager
from fastapi import WebSocket

from common.auth.dependencies import decode_token

logger = logging.getLogger(__name__)


class Message:
    """
    Standard message format for WebSocket communication with dynamic fields.
    
    Required Fields:
        type: Message type (handshake, thinking_delta, output, status, error, conversation_status, etc.)
    
    Optional Fields:
        action: Which action this response belongs to (e.g., "my_trials_deliverables_send_chat")
        message: Message content
        request_id: Request ID for tracking which response belongs to which request
        **kwargs: Any additional fields (conversation_id, status, can_send_message, etc.)
    
    Pattern:
        Frontend sends: {"action": "my_trials_deliverables_send_chat", "request_id": "req-123", ...}
        Backend responds: {
            "type": "output",
            "action": "my_trials_deliverables_send_chat",  # Which action this belongs to
            "request_id": "req-123",
            "message": "..."
        }
    
    Usage:
        # Simple message
        Message(type='status', message='processing')
        
        # With action
        Message(type='output', action='my_trials_deliverables_send_chat', message='Response')
        
        # With dynamic fields
        Message(
            type='conversation_status',
            action='my_trials_deliverables_get_chat_status',
            conversation_id=123,
            status='active',
            can_send_message=True
        )
    """
    def __init__(self, type: str, action: Optional[str] = None, message: Optional[str] = None, 
                 request_id: Optional[str] = None, **kwargs):
        self.type = type
        self.action = action
        self.message = message
        self.request_id = request_id
        # Store any additional fields
        self.__dict__.update(kwargs)
    
    def to_dict(self) -> dict:
        """Convert to dict, filtering out None values for cleaner JSON"""
        return {k: v for k, v in self.__dict__.items() if v is not None}


def generate_connection_id(org_id: Optional[int] = None, user_id: Optional[int] = None) -> str:
    """
    Generate a UNIQUE connection ID for each tab/device with user/org information.
    
    Multi-tab support: Each tab gets a unique connection ID with random suffix.
    This allows the same user to have multiple tabs open simultaneously.
    
    Format:
    1. ws-{org_id}-{user_id}-{uuid} (when both available) - Multi-tab support
    2. ws-{user_id}-{uuid} (when only user_id available)
    3. ws-unauth-{random} (when neither available - handled by caller)
    
    Args:
        org_id: Optional organization ID
        user_id: Optional user ID
        
    Returns:
        Unique connection ID string with random suffix
    """
    random_suffix = uuid.uuid4().hex[:8]  # 8 char random suffix for uniqueness
    
    if org_id and user_id:
        return f"ws-{org_id}-{user_id}-{random_suffix}"
    elif user_id:
        return f"ws-{user_id}-{random_suffix}"
    else:
        return None


class ConnectionManager:
    """
    Centralized WebSocket connection manager for the application.
    
    Features:
    - Multi-tab/multi-device support (each tab gets unique connection ID)
    - User-level broadcasting (send to all user's tabs)
    - Automatic cleanup of stale connections
    - Dead connection detection and removal
    - Handshake protocol for client synchronization
    - User online/offline tracking
    
    Usage:
        manager = ConnectionManager()
        await manager.connect(websocket, token)
        await manager.send_message("ws-123-456-abc123", Message(...))
        await manager.send_to_user(123, 456, {"type": "notification", ...})
        manager.disconnect("ws-123-456-abc123")
    """
    
    def __init__(self):
        # Map of connection_id -> WebSocket instance (one per tab)
        self.active_connections: Dict[str, WebSocket] = {}
        
        # Map of user_key -> Set[connection_ids] (all user's tabs)
        # user_key format: "org_id-user_id"
        # This allows broadcasting to all of a user's connections
        self.user_connections: Dict[str, set] = {}

    async def connect(self, websocket: WebSocket, kitsa_access_token: Optional[str] = None) -> str:
        """
        Connect a websocket with multi-tab support.
        Each new tab/device gets a unique connection ID with a random suffix.
        All of a user's connections are tracked together for broadcasting.
        
        Args:
            websocket: The WebSocket instance to connect
            kitsa_access_token: Optional JWT access token for user identification
            
        Returns:
            The generated unique connection_id string
        """
        try:
            # Extract user info from token
            org_id = None
            user_id = None
            
            if kitsa_access_token:
                try:
                    token_user = decode_token(kitsa_access_token)
                    org_id = token_user.get('active_org_id') if token_user else None
                    user_id = token_user.get('sub') if token_user else None
                except Exception as token_err:
                    logger.warning(f"Failed to decode token for connection ID generation: {token_err}")
            
            # Generate UNIQUE connection_id (with random suffix for multi-tab)
            connection_id = generate_connection_id(org_id=org_id, user_id=user_id)
            
            # Fallback to random ID if token parsing failed or no token provided
            if not connection_id:
                connection_id = f"ws-unauth-{uuid.uuid4().hex}"
            
            await websocket.accept()

            # Store connection
            self.active_connections[connection_id] = websocket

            # Track user's connections for broadcasting (if authenticated)
            if user_id:
                # Support both org-based and non-org users
                # user_key format: "org_id-user_id" or "None-user_id"
                user_key = f"{org_id}-{user_id}"
                if user_key not in self.user_connections:
                    self.user_connections[user_key] = set()
                self.user_connections[user_key].add(connection_id)
                
                org_info = f"org={org_id}" if org_id else "no_org"
                logger.info(
                    f"New WebSocket connection: {connection_id} "
                    f"(user={user_id}, {org_info}, total_tabs={len(self.user_connections[user_key])})"
                )
            else:
                logger.info(f"New unauthenticated WebSocket connection: {connection_id}")

            # Handshake so client knows their connection_id
            try:
                await websocket.send_text(json.dumps({
                    "type": "handshake",
                    "connection_id": connection_id,
                    "user_id": user_id,
                    "org_id": org_id
                }))
            except Exception as handshake_err:
                logger.warning(f"Failed sending handshake for {connection_id}: {handshake_err}")
            
            return connection_id
            
        except Exception as e:
            logger.error(f"Error connecting WebSocket: {e}")
            raise

    def disconnect(self, connection_id: str):
        """
        Disconnect a WebSocket connection and cleanup user tracking.
        
        Args:
            connection_id: The connection identifier to disconnect
        """
        try:
            if connection_id not in self.active_connections:
                # Still need to clean up user_connections even if not in active
                self._cleanup_user_connection(connection_id)
                return
            
            # Remove from active connections
            del self.active_connections[connection_id]

            # Remove from user connections tracking
            self._cleanup_user_connection(connection_id)
                
        except Exception as e:
            logger.error(f"Error disconnecting WebSocket {connection_id}: {e}")
    
    def _cleanup_user_connection(self, connection_id: str):
        """
        Helper to clean up user_connections tracking for a connection.
        Handles all connection ID formats.
        
        Args:
            connection_id: The connection identifier to clean up
        """
        try:
            # Parse connection_id to extract user_key
            # Format: 
            #   - With org: ws-{org_id}-{user_id}-{uuid} (4 parts)
            #   - No org: ws-{user_id}-{uuid} (3 parts)
            #   - Unauthenticated: ws-unauth-{uuid} (3 parts)
            parts = connection_id.split('-')
            
            user_key = None
            
            if len(parts) >= 4 and parts[0] == 'ws':  # ws-org-user-uuid
                # Handle case where UUID might have dashes
                org_id_part = parts[1]
                user_id_part = parts[2]
                user_key = f"{org_id_part}-{user_id_part}"
            elif len(parts) >= 3 and parts[0] == 'ws' and parts[1] != 'unauth':  # ws-user-uuid
                user_id_part = parts[1]
                user_key = f"None-{user_id_part}"
            else:
                # Unauthenticated or unrecognized format - no user_connections to clean
                logger.debug(f"WebSocket disconnected: {connection_id} (no user tracking)")
                return
            
            if user_key and user_key in self.user_connections:
                self.user_connections[user_key].discard(connection_id)
                remaining_tabs = len(self.user_connections[user_key])
                
                if not self.user_connections[user_key]:
                    del self.user_connections[user_key]
                    org_info = "with org" if parts[1] != "None" else "without org"
                    logger.info(f"WebSocket disconnected: {connection_id} (user went offline, {org_info})")
                else:
                    logger.info(
                        f"WebSocket disconnected: {connection_id} "
                        f"(user still has {remaining_tabs} tab(s) open)"
                    )
        except Exception as e:
            logger.error(f"Error cleaning up user connection {connection_id}: {e}")

    async def send_message(self, connection_id: str, message: Message):
        """
        Send message to a specific connection.
        
        Args:
            connection_id: Target connection identifier
            message: Message object to send
        """
        if connection_id in self.active_connections:
            try:
                # Convert to dict and filter out None values for cleaner JSON
                await self.active_connections[connection_id].send_text(json.dumps(message.to_dict()))
            except Exception as e:
                logger.error(f"Error sending message to {connection_id}: {e} for message: {message}")
                # Remove dead connection
                await self._remove_dead_connection(connection_id)

    async def send_to_user(self, org_id: Optional[int], user_id: int, message: dict):
        """
        Send message to ALL of a user's connections (all tabs/devices).
        This is the key method for multi-tab support!
        
        Supports both:
        - Org-based users: send_to_user(123, 456, message)
        - Non-org users: send_to_user(None, 456, message)
        
        Args:
            org_id: Organization ID (optional - can be None for users without org)
            user_id: User ID (required)
            message: Message dict to send (NOT Message dataclass)
        
        Example:
            # Org-based user
            await websocket_manager.send_to_user(
                org_id=123,
                user_id=456,
                message={"type": "notification", "title": "New message", "data": {...}}
            )
            
            # User without org (just logged in)
            await websocket_manager.send_to_user(
                org_id=None,
                user_id=456,
                message={"type": "welcome", "message": "Please select an organization"}
            )
        """
        # Support both org-based and non-org users
        # user_key format: "org_id-user_id" or "None-user_id"
        user_key = f"{org_id}-{user_id}"
        
        if user_key not in self.user_connections:
            org_info = f"in org {org_id}" if org_id else "without org_id"
            logger.warning(f"No connections found for user {user_id} {org_info}")
            return
        
        # Send to all user's connections (all their tabs)
        dead_connections = []
        connection_ids = list(self.user_connections[user_key])  # Copy to avoid modification during iteration
        
        for conn_id in connection_ids:
            if conn_id in self.active_connections:
                try:
                    await self.active_connections[conn_id].send_json(message)
                except Exception as e:
                    logger.error(f"Error sending to {conn_id}: {e}")
                    dead_connections.append(conn_id)
        
        # Clean up dead connections
        for conn_id in dead_connections:
            await self._remove_dead_connection(conn_id)
        
        org_info = f"in org {org_id}" if org_id else "without org_id"
        logger.debug(
            f"Sent message to user {user_id} {org_info} "
            f"({len(connection_ids)} tab(s), {len(dead_connections)} failed)"
        )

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
                await websocket.send_text(json.dumps(message.to_dict()))
            except Exception as e:
                logger.error(f"Error broadcasting to {connection_id}: {e}")
                dead_connections.append(connection_id)
        
        # Clean up dead connections
        for connection_id in dead_connections:
            await self._remove_dead_connection(connection_id)

    async def _remove_dead_connection(self, connection_id: str):
        """
        Remove a dead connection from all tracking.
        Uses disconnect() to ensure complete cleanup.
        
        Args:
            connection_id: The connection identifier to remove
        """
        logger.info(f"Removing dead connection: {connection_id}")
        self.disconnect(connection_id)

    def get_connection_count(self) -> int:
        """Get the total number of active connections (all tabs)."""
        return len(self.active_connections)
    
    def get_user_connection_count(self, org_id: Optional[int], user_id: int) -> int:
        """Get the number of active connections for a specific user (number of tabs)."""
        user_key = f"{org_id}-{user_id}"
        return len(self.user_connections.get(user_key, set()))
    
    def is_user_online(self, org_id: Optional[int], user_id: int) -> bool:
        """Check if a user has any active connections (is online)."""
        return self.get_user_connection_count(org_id, user_id) > 0

    def is_connected(self, connection_id: str) -> bool:
        """Check if a specific connection ID is currently connected."""
        return connection_id in self.active_connections
    
    def get_online_users_count(self) -> int:
        """Get the number of unique online users (regardless of how many tabs they have)."""
        return len(self.user_connections)
    
    async def graceful_shutdown(self):
        """
        Gracefully shutdown all WebSocket connections.
        
        Called during server shutdown to:
        1. Notify all clients of shutdown
        2. Close all connections cleanly
        3. Reset any stuck conversations to 'active' status
        
        This prevents conversations from being stuck in 'in_progress' state
        after server restart.
        """
        logger.info(f"Starting graceful WebSocket shutdown ({len(self.active_connections)} connections)")
        
        # Send shutdown notice to all clients
        shutdown_message = Message(
            type='server_shutdown',
            action='system_shutdown',
            message='Server is restarting. Please reconnect in a moment.'
        )
        
        close_tasks = []
        for connection_id, websocket in list(self.active_connections.items()):
            try:
                # Send shutdown notice
                await websocket.send_text(json.dumps(shutdown_message.to_dict()))
                # Close connection
                close_tasks.append(websocket.close(code=1001, reason="Server restarting"))
            except Exception as e:
                logger.warning(f"Error notifying {connection_id} of shutdown: {e}")
        
        # Wait for all closes with timeout
        if close_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*close_tasks, return_exceptions=True),
                    timeout=5.0
                )
            except asyncio.TimeoutError:
                logger.warning("Timeout waiting for WebSocket closes during shutdown")
        
        # Clear all tracking
        self.active_connections.clear()
        self.user_connections.clear()
        
        # Reset stuck conversations in database
        try:
            await self._reset_stuck_conversations()
        except Exception as e:
            logger.error(f"Error resetting stuck conversations during shutdown: {e}")
        
        logger.info("WebSocket graceful shutdown complete")
    
    async def _reset_stuck_conversations(self):
        """
        Reset all conversations stuck in 'initializing' or 'in_progress' status.
        Called during graceful shutdown.
        """
        try:
            from common.db.session import get_async_session
            from sqlalchemy import update, or_
            from common.sqlalchemy_models.my_trials._general.chat import Conversation
            
            async with get_async_session() as db:
                result = await db.execute(
                    update(Conversation)
                    .where(or_(
                        Conversation.status == 'initializing',
                        Conversation.status == 'in_progress'
                    ))
                    .values(status='active')
                )
                await db.commit()
                
                if result.rowcount > 0:
                    logger.info(f"Reset {result.rowcount} stuck conversations to 'active' during shutdown")
        except Exception as e:
            logger.error(f"Failed to reset stuck conversations: {e}", exc_info=True)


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
