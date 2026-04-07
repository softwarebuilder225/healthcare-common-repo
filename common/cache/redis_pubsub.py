"""
Redis Pub/Sub Manager for WebSocket Multi-Container Coordination

This module provides Redis Pub/Sub utilities for coordinating WebSocket messages
across multiple containers. It handles:
- Channel subscriptions (broadcast and user-specific)
- Message publishing and routing
- Reference counting for dynamic subscriptions
- Graceful shutdown handling

Architecture:
- Each container subscribes to Redis channels
- Published messages are received by all containers
- Each container routes messages to its local WebSocket connections

Channels:
- ws:broadcast - Global broadcast to all connections
- ws:user:{org_id}-{user_id} - User-specific messages (all tabs)

Usage:
    manager = WebSocketPubSubManager()
    await manager.start()
    
    # Subscribe to user channel
    await manager.subscribe_user_channel(org_id=123, user_id=456)
    
    # Publish to user
    await manager.publish_to_user(org_id=123, user_id=456, message={...})
    
    # Broadcast to all
    await manager.publish_broadcast(message={...})
    
    await manager.stop()
"""
import logging
import json
import asyncio
from typing import Optional, Callable, Dict
from redis.exceptions import ConnectionError as RedisConnectionError, TimeoutError as RedisTimeoutError

logger = logging.getLogger(__name__)


class WebSocketPubSubManager:
    """
    Redis Pub/Sub manager for WebSocket multi-container coordination.
    
    Responsibilities:
    - Subscribe/unsubscribe to Redis channels
    - Publish messages to channels
    - Listen for incoming messages and route to message handler
    - Track subscriptions with reference counting
    
    Does NOT:
    - Manage WebSocket connections (that's ConnectionManager's job)
    - Send messages to WebSockets directly
    """
    
    def __init__(self, message_handler: Optional[Callable] = None):
        """
        Initialize Redis Pub/Sub manager.
        
        Args:
            message_handler: Async callback function(channel: str, message: dict)
                           Called when a message arrives from Redis
        """
        self.redis_client = None
        self.pubsub = None
        self.pubsub_task: Optional[asyncio.Task] = None
        self.message_handler = message_handler
        
        # Track subscribed channels: {"channel_name": reference_count} example {"ws:user:org_id-user_id": reference_count}
        # Reference count tracks how many local connections for this user
        self.subscribed_channels: Dict[str, int] = {}
        
        # Flag to control listener lifecycle
        self._running = False
    
    async def start(self):
        """
        Start Redis Pub/Sub listener.
        Should be called on application startup.
        
        Subscribes to ws:broadcast channel initially.
        User-specific channels are subscribed dynamically.
        """
        try:
            from common.cache.redis_config import get_redis_client
            
            self.redis_client = await get_redis_client()
            self.pubsub = self.redis_client.pubsub()
            
            # Subscribe to broadcast channel
            await self.pubsub.subscribe("ws:broadcast")
            self.subscribed_channels["ws:broadcast"] = 1  # Always subscribed
            
            self._running = True
            
            # Start background listener task
            self.pubsub_task = asyncio.create_task(self._listen())
            
            logger.info("Redis Pub/Sub manager started for WebSocket coordination")
            
        except Exception as e:
            logger.error(f"Failed to start Redis Pub/Sub manager: {e}", exc_info=True)
            raise
    
    async def stop(self):
        """
        Stop Redis Pub/Sub listener.
        Should be called on application shutdown.
        """
        try:
            self._running = False
            
            if self.pubsub_task:
                self.pubsub_task.cancel()
                try:
                    await self.pubsub_task
                except asyncio.CancelledError:
                    pass
            
            if self.pubsub:
                try:
                    await self.pubsub.unsubscribe()
                    await self.pubsub.close()
                except (RedisConnectionError, RedisTimeoutError, ConnectionRefusedError, OSError) as e:
                    # Redis already closed during shutdown - this is fine
                    logger.debug(f"Redis already closed during Pub/Sub cleanup: {e}")
            
            self.subscribed_channels.clear()
            
            logger.info("Redis Pub/Sub manager stopped")
            
        except Exception as e:
            logger.error(f"Error stopping Redis Pub/Sub manager: {e}", exc_info=True)
    
    async def _listen(self):
        """
        Background task that listens for Redis Pub/Sub messages.
        Routes messages to the registered message_handler.
        """
        try:
            logger.info("Redis Pub/Sub listener started")
            
            async for message in self.pubsub.listen():
                if not self._running:
                    break
                
                # Skip subscription confirmation messages
                if message['type'] != 'message':
                    continue
                
                try:
                    channel = message['channel'].decode('utf-8')
                    data = message['data'].decode('utf-8')
                    message_data = json.loads(data)
                    
                    # Route to message handler if registered
                    if self.message_handler:
                        await self.message_handler(channel, message_data)
                    
                except Exception as e:
                    logger.error(f"Error processing Pub/Sub message: {e}", exc_info=True)
            
            logger.info("Redis Pub/Sub listener stopped")
            
        except asyncio.CancelledError:
            logger.info("Redis Pub/Sub listener cancelled")
        except (RedisConnectionError, RedisTimeoutError, ConnectionRefusedError, OSError) as e:
            if self._running:
                logger.info("Redis Pub/Sub listener stopped due to connection loss (shutdown race condition)")
                self._running = False
            else:
                logger.debug(f"Redis connection closed during shutdown (expected): {type(e).__name__}")
        except Exception as e:
            logger.error(f"Redis Pub/Sub listener error: {e}", exc_info=True)
    
    async def subscribe_user_channel(self, org_id: Optional[int], user_id: int):
        """
        Subscribe to a user-specific channel.
        Uses reference counting for multi-tab support.
        
        Args:
            org_id: Organization ID (optional)
            user_id: User ID (required)
        """
        try:
            if not self.pubsub:
                logger.warning("Cannot subscribe - Pub/Sub not initialized")
                return
            
            user_key = f"{org_id}-{user_id}" if org_id else f"None-{user_id}"
            channel = f"ws:user:{user_key}"
            
            if channel in self.subscribed_channels:
                # Already subscribed - increment reference count
                self.subscribed_channels[channel] += 1
                logger.debug(f"User channel {channel} ref_count={self.subscribed_channels[channel]}")
            else:
                # First subscription for this user
                await self.pubsub.subscribe(channel)
                self.subscribed_channels[channel] = 1
                logger.info(f"Subscribed to user channel: {channel}")
                
        except Exception as e:
            logger.error(f"Error subscribing to user channel: {e}", exc_info=True)
    
    async def unsubscribe_user_channel(self, org_id: Optional[int], user_id: int):
        """
        Unsubscribe from a user-specific channel.
        Uses reference counting - only unsubscribes when count reaches 0.
        
        Args:
            org_id: Organization ID (optional)
            user_id: User ID (required)
        """
        try:
            if not self.pubsub:
                return
            
            user_key = f"{org_id}-{user_id}" if org_id else f"None-{user_id}"
            channel = f"ws:user:{user_key}"
            
            if channel not in self.subscribed_channels:
                return
            
            # Decrement reference count
            self.subscribed_channels[channel] -= 1
            
            if self.subscribed_channels[channel] <= 0:
                # No more local connections - unsubscribe
                await self.pubsub.unsubscribe(channel)
                del self.subscribed_channels[channel]
                logger.info(f"Unsubscribed from user channel: {channel}")
            else:
                logger.debug(f"User channel {channel} ref_count={self.subscribed_channels[channel]}")
                
        except Exception as e:
            logger.error(f"Error unsubscribing from user channel: {e}", exc_info=True)
    
    async def publish_to_user(self, org_id: Optional[int], user_id: int, message: dict):
        """
        Publish a message to a specific user's channel.
        All containers subscribed to this channel will receive it.
        
        Args:
            org_id: Organization ID (optional)
            user_id: User ID (required)
            message: Message dict to publish
        """
        try:
            if not self.redis_client:
                logger.error("Cannot publish - Redis client not initialized")
                return
            
            user_key = f"{org_id}-{user_id}"
            channel = f"ws:user:{user_key}"
            
            await self.redis_client.publish(channel, json.dumps(message))
            logger.debug(f"Published message to {channel}")
            
        except Exception as e:
            logger.error(f"Error publishing to user channel: {e}", exc_info=True)
    
    async def publish_broadcast(self, message: dict, exclude_connection_id: Optional[str] = None):
        """
        Publish a broadcast message to all connections.
        All containers will receive this message.
        
        Args:
            message: Message dict to broadcast
            exclude_connection_id: Optional connection ID to exclude
        """
        try:
            if not self.redis_client:
                logger.error("Cannot broadcast - Redis client not initialized")
                return
            
            # Add exclusion info if provided
            if exclude_connection_id:
                message['_exclude_connection_id'] = exclude_connection_id
            
            await self.redis_client.publish('ws:broadcast', json.dumps(message))
            logger.debug("Published broadcast message")
            
        except Exception as e:
            logger.error(f"Error publishing broadcast: {e}", exc_info=True)
    
    def is_running(self) -> bool:
        """Check if Pub/Sub listener is running"""
        return self._running
    
    def get_subscribed_channel_count(self) -> int:
        """Get number of subscribed channels"""
        return len(self.subscribed_channels)
