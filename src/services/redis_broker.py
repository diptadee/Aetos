"""
Redis Message Broker - Handles communication between agents and services
"""

import redis
import json
import threading
from typing import Dict, Callable, Optional
from datetime import datetime
import logging


class RedisBroker:
    """
    Redis message broker for inter-agent communication:
    - Publishes messages between agents
    - Handles subscriptions to channels
    - Manages connection health with circuit breaker pattern
    """
    
    def __init__(self, host: str = 'localhost', port: int = 6379, db: int = 0):
        self.host = host
        self.port = port
        self.db = db
        self.client = None
        self.pubsub = None
        self.subscribers = {}
        self.connection_healthy = False
        
        self._connect()
    
    def _connect(self):
        """Establish Redis connection with retry logic"""
        try:
            self.client = redis.Redis(
                host=self.host,
                port=self.port,
                db=self.db,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True
            )
            
            # Test connection
            self.client.ping()
            self.connection_healthy = True
            self.pubsub = self.client.pubsub()
            logging.info("Redis connection established successfully")
            
        except redis.ConnectionError as e:
            logging.error(f"Failed to connect to Redis: {e}")
            self.connection_healthy = False
    
    def publish_message(self, channel: str, message: Dict) -> bool:
        """Publish message to a Redis channel"""
        if not self.connection_healthy:
            self._connect()
        
        try:
            message_data = {
                'timestamp': datetime.now().isoformat(),
                'data': message
            }
            
            result = self.client.publish(channel, json.dumps(message_data))
            return result > 0
            
        except redis.RedisError as e:
            logging.error(f"Failed to publish message to {channel}: {e}")
            self.connection_healthy = False
            return False
    
    def subscribe_to_channel(self, channel: str, callback: Callable[[Dict], None]):
        """Subscribe to a Redis channel with callback"""
        if channel not in self.subscribers:
            self.subscribers[channel] = []
        
        self.subscribers[channel].append(callback)
        
        if self.pubsub:
            self.pubsub.subscribe(channel)
            threading.Thread(
                target=self._listen_for_messages,
                args=(channel,),
                daemon=True
            ).start()
    
    def _listen_for_messages(self, channel: str):
        """Listen for messages on subscribed channels"""
        try:
            for message in self.pubsub.listen():
                if message['type'] == 'message' and message['channel'] == channel:
                    try:
                        data = json.loads(message['data'])
                        for callback in self.subscribers.get(channel, []):
                            callback(data)
                    except json.JSONDecodeError as e:
                        logging.error(f"Failed to decode message from {channel}: {e}")
                        
        except redis.RedisError as e:
            logging.error(f"Redis subscription error on {channel}: {e}")
            self.connection_healthy = False
    
    def get_client(self) -> Optional[redis.Redis]:
        """Get Redis client instance"""
        if self.connection_healthy:
            return self.client
        return None