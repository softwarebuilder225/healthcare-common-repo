"""
Application-level WebSocket utilities for managing real-time connections.

This module provides:
1. WebSocket connection management (ConnectionManager) with Redis Pub/Sub for multi-container support
2. Database session management for WebSocket handlers

Architecture:
- Each container maintains local WebSocket connections
- Redis Pub/Sub (via WebSocketPubSubManager in cache/) coordinates message delivery across containers
- When sending a message, publish to Redis channel
- All containers receive the message and check if they have that user's connection
- Container with the connection sends via WebSocket

Quick Start:

# 1. Connect a WebSocket
connection_id = await websocket_manager.connect(websocket, token)

# 2. ⭐ RECOMMENDED: Explicit database selection (like REST API)
# In websocket_routes.py:
async with get_multi_db_session("website") as db_m:
    async with get_multi_db_session("portal") as db_t:
        await handler(form, db_m, db_t, connection_id, user_id, org_id)

# In your handler:
async def handler(form, db_m, db_t, connection_id, user_id, org_id):
    result = await db_t.execute(query)
    await websocket_manager.send_message(connection_id, Message(...))

# Note: The helper functions (handle_websocket_db_request, get_websocket_db_session)
# are deprecated. Use explicit database selection for better control.
"""
import logging
import json
import uuid
import asyncio
from typing import Dict, Optional
from fastapi import WebSocket

from common.auth.dependencies import decode_token
from common.cache.redis_pubsub import WebSocketPubSubManager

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
    Distributed WebSocket connection manager using Redis Pub/Sub.
    
    Architecture:
    - Each container maintains local WebSocket connections (self.active_connections)
    - Redis Pub/Sub (via WebSocketPubSubManager) coordinates message delivery across containers
    - Messages published to Redis channels are received by all containers
    - Each container checks if it has the target connection and sends if present
    
    Features:
    - Multi-container support (scales horizontally)
    - Multi-tab/multi-device support (each tab gets unique connection ID)
    - User-level broadcasting (send to all user's tabs across all containers)
    - Automatic cleanup of stale connections
    - Dead connection detection and removal
    - Handshake protocol for client synchronization
    
    Redis Channels (managed by WebSocketPubSubManager):
    - ws:user:{org_id}-{user_id} - Send to specific user (all tabs)
    - ws:broadcast - Send to all connections globally
    
    Usage:
        manager = ConnectionManager()
        await manager.start_pubsub_listener()  # On app startup
        await manager.connect(websocket, token)
        await manager.send_message("ws-123-456-abc123", Message(...))
        await manager.send_to_user(123, 456, {"type": "notification", ...})
        manager.disconnect("ws-123-456-abc123")
        await manager.stop_pubsub_listener()  # On app shutdown
    """
    
    def __init__(self):
        # Map of connection_id -> WebSocket instance (LOCAL to this container)
        self.active_connections: Dict[str, WebSocket] = {}
        
        # Redis Pub/Sub manager for multi-container coordination
        self.pubsub_manager = WebSocketPubSubManager(message_handler=self._handle_redis_message)
    
    async def start_pubsub_listener(self):
        """
        Start Redis Pub/Sub listener for cross-container message coordination.
        Should be called on application startup.
        
        Delegates to WebSocketPubSubManager from cache/redis_pubsub.py
        """
        try:
            await self.pubsub_manager.start()
            logger.info("WebSocket ConnectionManager: Redis Pub/Sub listener started")
        except Exception as e:
            logger.error(f"Failed to start Redis Pub/Sub listener: {e}", exc_info=True)
            raise
    
    async def stop_pubsub_listener(self):
        """
        Stop Redis Pub/Sub listener.
        Should be called on application shutdown.
        
        Delegates to WebSocketPubSubManager from cache/redis_pubsub.py
        """
        try:
            await self.pubsub_manager.stop()
            logger.info("WebSocket ConnectionManager: Redis Pub/Sub listener stopped")
        except Exception as e:
            logger.error(f"Error stopping Redis Pub/Sub listener: {e}", exc_info=True)
    
    async def _handle_redis_message(self, channel: str, message_data: dict):
        """
        Message handler callback for Redis Pub/Sub messages.
        Routes messages to appropriate WebSocket connections.
        
        Args:
            channel: Redis channel name (ws:broadcast or ws:user:xxx)
            message_data: Message dict from Redis
        """
        try:
            if channel == 'ws:broadcast':
                # Global broadcast - send to all local connections
                await self._send_broadcast_to_local_connections(message_data)
            elif channel.startswith('ws:user:'):
                # User-specific message - send to matching local connections
                user_key = channel.replace('ws:user:', '')
                await self._send_to_local_user_connections(user_key, message_data)
        except Exception as e:
            logger.error(f"Error handling Redis message from {channel}: {e}", exc_info=True)
    
    async def _send_broadcast_to_local_connections(self, message_data: dict):
        """
        Send broadcast message to all local connections except excluded one.
        
        Args:
            message_data: Message dict (may contain _exclude_connection_id)
        """
        exclude_conn_id = message_data.get('_exclude_connection_id')
        
        dead_connections = []
        for connection_id, websocket in self.active_connections.items():
            if connection_id == exclude_conn_id:
                continue
            try:
                await websocket.send_json(message_data)
            except Exception as e:
                logger.error(f"Error broadcasting to {connection_id}: {e}")
                dead_connections.append(connection_id)
        
        # Clean up dead connections
        for connection_id in dead_connections:
            await self._remove_dead_connection(connection_id)
    
    async def _send_to_local_user_connections(self, user_key: str, message_data: dict):
        """
        Send message to any local connections matching the user_key.
        
        Args:
            user_key: Format "org_id-user_id" or "None-user_id"
            message_data: Message to send
        """
        # Find all local connections for this user
        matching_connections = []
        
        for connection_id in self.active_connections.keys():
            # Parse connection_id to extract user_key
            # Format: ws-{org_id}-{user_id}-{uuid} or ws-{user_id}-{uuid}
            parts = connection_id.split('-')
            
            conn_user_key = None
            if len(parts) >= 4 and parts[0] == 'ws':  # ws-org-user-uuid
                conn_user_key = f"{parts[1]}-{parts[2]}"
            elif len(parts) >= 3 and parts[0] == 'ws' and parts[1] != 'unauth':  # ws-user-uuid
                conn_user_key = f"None-{parts[1]}"
            
            if conn_user_key == user_key:
                matching_connections.append(connection_id)
        
        # Send to matching connections
        if matching_connections:
            dead_connections = []
            for conn_id in matching_connections:
                try:
                    await self.active_connections[conn_id].send_json(message_data)
                except Exception as e:
                    logger.error(f"Error sending to {conn_id}: {e}")
                    dead_connections.append(conn_id)
            
            # Clean up dead connections
            for conn_id in dead_connections:
                await self._remove_dead_connection(conn_id)
            
            logger.debug(f"Sent message to {len(matching_connections)} local connection(s) for user {user_key}")
        else:
            # This container doesn't have this user - another container handles it
            logger.debug(f"No local connections for user {user_key} (handled by another container)")

    async def _subscribe_to_user_channel(self, org_id: Optional[int], user_id: int):
        """
        Subscribe to a user-specific channel in Redis Pub/Sub.
        Delegates to WebSocketPubSubManager.
        
        Args:
            org_id: Organization ID (optional)
            user_id: User ID (required)
        """
        await self.pubsub_manager.subscribe_user_channel(org_id, user_id)

    async def _unsubscribe_from_user_channel(self, org_id: Optional[int], user_id: int):
        """
        Unsubscribe from a user-specific channel.
        Delegates to WebSocketPubSubManager.
        
        Args:
            org_id: Organization ID (optional)
            user_id: User ID (required)
        """
        await self.pubsub_manager.unsubscribe_user_channel(org_id, user_id)

    async def connect(self, websocket: WebSocket, kitsa_access_token: Optional[str] = None) -> str:
        """
        Connect a websocket and store it locally in this container.
        Each new tab/device gets a unique connection ID with a random suffix.
        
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

            # Store connection locally in this container
            self.active_connections[connection_id] = websocket
            
            # Subscribe to user-specific channel if not already subscribed
            if user_id:
                await self._subscribe_to_user_channel(org_id, user_id)
            
            org_info = f"org={org_id}" if org_id else "no_org"
            logger.info(
                f"New WebSocket connection: {connection_id} "
                f"(user={user_id}, {org_info}, local_connections={len(self.active_connections)})"
            )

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
        Disconnect a WebSocket connection from local tracking.
        
        Args:
            connection_id: The connection identifier to disconnect
        """
        try:
            if connection_id in self.active_connections:
                # Extract user info from connection_id to unsubscribe if needed
                parts = connection_id.split('-')
                org_id = None
                user_id = None
                
                if len(parts) >= 4 and parts[0] == 'ws':  # ws-org-user-uuid
                    org_id = int(parts[1]) if parts[1] != 'None' else None
                    user_id = int(parts[2])
                elif len(parts) >= 3 and parts[0] == 'ws' and parts[1] != 'unauth':  # ws-user-uuid
                    user_id = int(parts[1])
                
                del self.active_connections[connection_id]
                
                # Unsubscribe from user channel if no more connections for this user
                if user_id:
                    asyncio.create_task(self._unsubscribe_from_user_channel(org_id, user_id))
                
                logger.info(f"WebSocket disconnected: {connection_id} (local_connections={len(self.active_connections)})")
            else:
                logger.debug(f"WebSocket disconnect called for non-existent connection: {connection_id}")
                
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
                # Convert to dict and filter out None values for cleaner JSON
                await self.active_connections[connection_id].send_text(json.dumps(message.to_dict()))
            except Exception as e:
                logger.error(f"Error sending message to {connection_id}: {e} for message: {message}")
                # Remove dead connection
                await self._remove_dead_connection(connection_id)

    async def send_to_user(self, org_id: Optional[int], user_id: int, message: dict):
        """
        Send message to ALL of a user's connections across ALL containers.
        Uses Redis Pub/Sub to broadcast to all containers.
        
        Multi-container/multi-tab flow:
        1. Publish message to Redis channel "ws:user:{org_id}-{user_id}"
        2. ALL containers receive the message via their Pub/Sub listener
        3. Each container checks if it has any connections for this user
        4. Containers with matching connections send via WebSocket
        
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
        await self.pubsub_manager.publish_to_user(org_id, user_id, message)

    async def broadcast(self, message: Message, exclude: Optional[str] = None):
        """
        Broadcast a message to all active connections across ALL containers.
        Uses Redis Pub/Sub to reach all containers.
        
        Multi-container flow:
        1. Publish message to Redis channel "ws:broadcast"
        2. ALL containers receive the message via their Pub/Sub listener
        3. Each container sends to all its local connections (except excluded)
        
        Args:
            message: Message to broadcast
            exclude: Optional connection_id to exclude from broadcast
        """
        message_dict = message.to_dict()
        await self.pubsub_manager.publish_broadcast(message_dict, exclude_connection_id=exclude)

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
        """Get the total number of active connections in this container."""
        return len(self.active_connections)
    
    def get_user_connection_count(self, org_id: Optional[int], user_id: int) -> int:
        """
        Get the number of active connections for a specific user in this container only.
        Note: In multi-container setup, user may have more connections in other containers.
        """
        user_key = f"{org_id}-{user_id}"
        
        # Count local connections matching this user
        count = 0
        for connection_id in self.active_connections.keys():
            parts = connection_id.split('-')
            conn_user_key = None
            
            if len(parts) >= 4 and parts[0] == 'ws':
                conn_user_key = f"{parts[1]}-{parts[2]}"
            elif len(parts) >= 3 and parts[0] == 'ws' and parts[1] != 'unauth':
                conn_user_key = f"None-{parts[1]}"
            
            if conn_user_key == user_key:
                count += 1
        
        return count
    
    def is_user_online(self, org_id: Optional[int], user_id: int) -> bool:
        """
        Check if a user has any active connections in this container.
        Note: In multi-container setup, user may be online in other containers.
        """
        return self.get_user_connection_count(org_id, user_id) > 0

    def is_connected(self, connection_id: str) -> bool:
        """Check if a specific connection ID is currently connected in this container."""
        return connection_id in self.active_connections
    
    def get_online_users_count(self) -> int:
        """
        Get the number of unique online users in this container.
        Note: In multi-container setup, total online users may be higher.
        """
        unique_users = set()
        
        for connection_id in self.active_connections.keys():
            parts = connection_id.split('-')
            user_key = None
            
            if len(parts) >= 4 and parts[0] == 'ws':
                user_key = f"{parts[1]}-{parts[2]}"
            elif len(parts) >= 3 and parts[0] == 'ws' and parts[1] != 'unauth':
                user_key = f"None-{parts[1]}"
            
            if user_key:
                unique_users.add(user_key)
        
        return len(unique_users)
    
    async def graceful_shutdown(self):
        """
        Gracefully shutdown all WebSocket connections and Redis Pub/Sub.
        
        Called during server shutdown to:
        1. Notify all clients of shutdown
        2. Close all connections cleanly
        3. Stop Redis Pub/Sub listener
        4. Reset any stuck conversations to 'active' status
        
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
        
        # Stop Redis Pub/Sub listener
        await self.stop_pubsub_listener()
        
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
            from common.sqlalchemy_models.my_trials._agent.chat import Conversation
            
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
