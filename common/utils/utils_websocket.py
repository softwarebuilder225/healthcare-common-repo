"""
Application-level WebSocket utilities for managing real-time connections.

This module provides:
1. WebSocket connection management (ConnectionManager) with Redis Pub/Sub for multi-container support
2. Database session management for WebSocket handlers (2 simple patterns)

Architecture:
- Each container maintains local WebSocket connections
- Redis Pub/Sub coordinates message delivery across containers
- When sending a message, publish to Redis channel
- All containers receive the message and check if they have that user's connection
- Container with the connection sends via WebSocket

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
from redis.exceptions import ConnectionError as RedisConnectionError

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
    Distributed WebSocket connection manager using Redis Pub/Sub.
    
    Architecture:
    - Each container maintains local WebSocket connections (self.active_connections)
    - Redis Pub/Sub coordinates message delivery across all containers
    - Messages published to Redis channels are received by all containers
    - Each container checks if it has the target connection and sends if present
    
    Features:
    - Multi-container support (scales horizontally)
    - Multi-tab/multi-device support (each tab gets unique connection ID)
    - User-level broadcasting (send to all user's tabs across all containers)
    - Automatic cleanup of stale connections
    - Dead connection detection and removal
    - Handshake protocol for client synchronization
    
    Redis Channels:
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
        
        # Redis Pub/Sub components
        self.redis_client = None
        self.pubsub = None
        self.pubsub_task: Optional[asyncio.Task] = None
        
        # Track subscribed user channels: {"ws:user:org_id-user_id": reference_count}
        # Reference count tracks how many local connections for this user
        self.subscribed_channels: Dict[str, int] = {}
        
        # Flag to stop pub/sub listener
        self._running = False
    
    async def start_pubsub_listener(self):
        """
        Start Redis Pub/Sub listener for cross-container message coordination.
        Should be called on application startup.
        
        Subscribes to:
        - ws:broadcast - Global broadcast channel
        - User channels are subscribed dynamically when users connect
        
        Note: Uses exact channel subscriptions (not patterns) for Redis cluster mode compatibility.
        Valkey/Redis in cluster mode does not support PSUBSCRIBE pattern matching.
        """
        try:
            from common.cache.redis_config import get_redis_client
            
            self.redis_client = await get_redis_client()
            self.pubsub = self.redis_client.pubsub()
            
            # Subscribe to broadcast channel only (exact match)
            # User-specific channels are subscribed dynamically when users connect
            await self.pubsub.subscribe("ws:broadcast")
            
            self._running = True
            
            # Start background task to listen for messages
            self.pubsub_task = asyncio.create_task(self._pubsub_listener())
            
            logger.info("WebSocket Redis Pub/Sub listener started (cluster-compatible mode)")
            
        except Exception as e:
            logger.error(f"Failed to start Redis Pub/Sub listener: {e}", exc_info=True)
            raise
    
    async def stop_pubsub_listener(self):
        """
        Stop Redis Pub/Sub listener.
        Should be called on application shutdown.
        """
        try:
            # Set flag first so listener knows we're shutting down
            self._running = False
            
            if self.pubsub_task:
                self.pubsub_task.cancel()
                try:
                    await self.pubsub_task
                except asyncio.CancelledError:
                    pass
            
            # Try to cleanly unsubscribe, but don't fail if Redis is already gone
            if self.pubsub:
                try:
                    await self.pubsub.unsubscribe()
                    await self.pubsub.close()
                except (RedisConnectionError, ConnectionRefusedError, OSError) as e:
                    # Redis already closed (e.g., during shutdown sequence)
                    # This is fine - we were shutting down anyway
                    logger.debug(f"Redis already closed during pub/sub cleanup: {e}")
            
            logger.info("WebSocket Redis Pub/Sub listener stopped")
            
        except Exception as e:
            logger.error(f"Error stopping Redis Pub/Sub listener: {e}", exc_info=True)
    
    async def _pubsub_listener(self):
        """
        Background task that listens for Redis Pub/Sub messages.
        When a message arrives, checks if this container has the target connection(s).
        
        Note: Only handles 'message' type (exact subscriptions), not 'pmessage' (patterns)
        for Redis cluster mode compatibility.
        """
        try:
            logger.info("Redis Pub/Sub listener task started")
            
            async for message in self.pubsub.listen():
                if not self._running:
                    break
                
                # Skip subscription confirmation messages (subscribe, unsubscribe)
                if message['type'] != 'message':
                    continue
                
                try:
                    # Extract channel and data (exact subscription only)
                    channel = message['channel'].decode('utf-8')
                    data = message['data'].decode('utf-8')
                    
                    message_data = json.loads(data)
                    
                    # Route based on channel type
                    if channel == 'ws:broadcast':
                        # Global broadcast - send to all local connections
                        await self._handle_broadcast_message(message_data)
                    elif channel.startswith('ws:user:'):
                        # User-specific message - send to matching local connections
                        user_key = channel.replace('ws:user:', '')
                        await self._handle_user_message(user_key, message_data)
                    
                except Exception as e:
                    logger.error(f"Error processing pub/sub message: {e}", exc_info=True)
            
            logger.info("Redis Pub/Sub listener task stopped")
            
        except asyncio.CancelledError:
            logger.info("Redis Pub/Sub listener task cancelled")
        except (RedisConnectionError, ConnectionRefusedError, OSError) as e:
            # During shutdown, Redis connection may close while we're listening
            # This can happen if Redis cleanup occurs before WebSocket shutdown
            if self._running:
                # Still supposed to be running - likely shutdown race condition
                # Redis resource cleanup happened before WebSocket shutdown
                logger.info(f"Redis Pub/Sub listener stopped due to connection loss (likely shutdown race condition)")
                # Set flag so stop_pubsub_listener knows we already stopped
                self._running = False
            else:
                # Expected graceful shutdown
                logger.debug(f"Redis connection closed during shutdown (expected): {type(e).__name__}")
        except Exception as e:
            logger.error(f"Redis Pub/Sub listener task error: {e}", exc_info=True)
    
    async def _handle_broadcast_message(self, message_data: dict):
        """
        Handle global broadcast message from Redis.
        Send to all local connections except excluded one.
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
    
    async def _handle_user_message(self, user_key: str, message_data: dict):
        """
        Handle user-specific message from Redis.
        Send to any local connections matching the user_key.
        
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
            # This container doesn't have this user - that's fine, another container does
            logger.debug(f"No local connections for user {user_key} (handled by another container)")

    async def _subscribe_to_user_channel(self, org_id: Optional[int], user_id: int):
        """
        Subscribe to a user-specific channel in Redis Pub/Sub.
        Uses reference counting to avoid redundant subscriptions for multi-tab users.
        
        Args:
            org_id: Organization ID (optional)
            user_id: User ID (required)
        """
        try:
            if not self.pubsub:
                return
            
            # Build channel name
            user_key = f"{org_id}-{user_id}" if org_id else f"None-{user_id}"
            channel = f"ws:user:{user_key}"
            
            # Increment reference count or initialize
            if channel in self.subscribed_channels:
                self.subscribed_channels[channel] += 1
                logger.debug(f"User channel {channel} already subscribed (ref_count={self.subscribed_channels[channel]})")
            else:
                # First subscription for this user in this container
                await self.pubsub.subscribe(channel)
                self.subscribed_channels[channel] = 1
                logger.info(f"Subscribed to user channel: {channel}")
                
        except Exception as e:
            logger.error(f"Error subscribing to user channel: {e}", exc_info=True)

    async def _unsubscribe_from_user_channel(self, org_id: Optional[int], user_id: int):
        """
        Unsubscribe from a user-specific channel when no more local connections exist.
        Uses reference counting to keep subscription if other tabs still connected.
        
        Args:
            org_id: Organization ID (optional)
            user_id: User ID (required)
        """
        try:
            if not self.pubsub:
                return
            
            # Build channel name
            user_key = f"{org_id}-{user_id}" if org_id else f"None-{user_id}"
            channel = f"ws:user:{user_key}"
            
            if channel not in self.subscribed_channels:
                return
            
            # Decrement reference count
            self.subscribed_channels[channel] -= 1
            
            # If no more local connections for this user, unsubscribe
            if self.subscribed_channels[channel] <= 0:
                await self.pubsub.unsubscribe(channel)
                del self.subscribed_channels[channel]
                logger.info(f"Unsubscribed from user channel: {channel}")
            else:
                logger.debug(f"User channel {channel} still has local connections (ref_count={self.subscribed_channels[channel]})")
                
        except Exception as e:
            logger.error(f"Error unsubscribing from user channel: {e}", exc_info=True)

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
        try:
            # Build user_key: "org_id-user_id" or "None-user_id"
            user_key = f"{org_id}-{user_id}"
            
            # Publish to Redis - ALL containers will receive this
            channel = f"ws:user:{user_key}"
            
            if self.redis_client:
                await self.redis_client.publish(channel, json.dumps(message))
                logger.debug(f"Published message to Redis channel: {channel}")
            else:
                logger.error("Redis client not initialized - cannot send message")
        
        except Exception as e:
            logger.error(f"Error publishing message to user {user_id}: {e}", exc_info=True)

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
        try:
            # Prepare message with exclusion info
            message_dict = message.to_dict()
            if exclude:
                message_dict['_exclude_connection_id'] = exclude
            
            # Publish to Redis - ALL containers will receive this
            if self.redis_client:
                await self.redis_client.publish('ws:broadcast', json.dumps(message_dict))
                logger.debug("Published broadcast message to Redis")
            else:
                logger.error("Redis client not initialized - cannot broadcast")
        
        except Exception as e:
            logger.error(f"Error broadcasting message: {e}", exc_info=True)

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
