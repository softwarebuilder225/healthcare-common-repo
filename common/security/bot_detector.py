"""
Bot Detection Middleware for FastAPI

Detects and blocks malicious bots, scrapers, and suspicious activity patterns.
"""

import logging
import re
import time
from typing import Set, List, Optional, Dict
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


class BotDetectionConfig:
    """Configuration for bot detection rules"""
    
    # Known bot/scraper User-Agent patterns (case-insensitive)
    BLOCKED_USER_AGENTS = [
        # Generic scrapers
        r"bot", r"crawler", r"spider", r"scraper", r"scrape",
        # HTTP libraries often used for scraping
        r"python-requests", r"curl", r"wget", r"httpie", r"axios",
        r"got\b", r"node-fetch", r"undici",
        # Headless browsers (unless legitimate)
        r"headless", r"phantomjs", r"selenium", r"puppeteer",
        # Known scraping tools
        r"scrapy", r"beautifulsoup", r"mechanize", r"jsoup",
        # Penetration testing tools
        r"nikto", r"nmap", r"masscan", r"sqlmap", r"metasploit",
        # Generic bots
        r"ahrefsbot", r"semrushbot", r"mj12bot", r"dotbot", r"rogerbot",
        r"exabot", r"facebookexternalhit", r"ia_archiver",
    ]
    
    # Legitimate bots to whitelist (search engines, monitoring)
    WHITELISTED_USER_AGENTS = [
        r"googlebot", r"bingbot", r"slackbot", r"twitterbot",
        r"facebookbot", r"linkedinbot", r"pinterestbot",
        r"uptimerobot", r"pingdom", r"newrelic",
    ]
    
    # Suspicious patterns in request paths (sequential scanning)
    SUSPICIOUS_PATTERNS = [
        r"/\.env",           # Env file probing
        r"/\.git",           # Git directory probing
        r"/admin",           # Admin panel scanning
        r"/wp-admin",        # WordPress scanning
        r"/phpmyadmin",      # Database admin scanning
        r"\.php$",           # PHP file probing on Python app
        r"/\.aws",           # AWS credentials probing
        r"/config",          # Config file probing
    ]
    
    # Request rate thresholds for pattern detection
    SEQUENTIAL_REQUEST_THRESHOLD = 10  # requests in window
    SEQUENTIAL_WINDOW_SECONDS = 5      # time window
    
    # Minimum request interval (requests faster than this are suspicious)
    MIN_REQUEST_INTERVAL_MS = 100  # milliseconds
    
    # Paths to exclude from sequential scanning detection
    # These endpoints naturally make rapid sequential requests
    SEQUENTIAL_SCAN_EXCLUDED_PATHS = [
        r"^/site/site_list_map/",  # Map tiles load multiple adjacent tiles rapidly
    ]
    
    @classmethod
    def is_blocked_user_agent(cls, user_agent: str) -> bool:
        """Check if user agent matches blocked patterns"""
        if not user_agent:
            return True  # Block empty user agents
        
        user_agent_lower = user_agent.lower()
        
        # Check whitelist first
        for pattern in cls.WHITELISTED_USER_AGENTS:
            if re.search(pattern, user_agent_lower):
                return False
        
        # Check blocklist
        for pattern in cls.BLOCKED_USER_AGENTS:
            if re.search(pattern, user_agent_lower):
                return True
        
        return False
    
    @classmethod
    def is_suspicious_path(cls, path: str) -> bool:
        """Check if request path matches suspicious patterns"""
        for pattern in cls.SUSPICIOUS_PATTERNS:
            if re.search(pattern, path, re.IGNORECASE):
                return True
        return False
    
    @classmethod
    def should_check_sequential_scanning(cls, path: str) -> bool:
        """Check if path should be monitored for sequential scanning"""
        # Check if path is in exclusion list
        for pattern in cls.SEQUENTIAL_SCAN_EXCLUDED_PATHS:
            if re.match(pattern, path):
                return False
        return True


class BotDetector:
    """Detect bot-like behavior patterns"""
    
    def __init__(self, redis_client=None):
        self.redis = redis_client
        self.logger = logging.getLogger(__name__)
        # In-memory cache for when Redis is unavailable
        self.memory_cache: Dict[str, List[float]] = {}
        self.cache_cleanup_interval = 300  # Clean cache every 5 minutes
        self.last_cleanup = time.time()
    
    def _cleanup_memory_cache(self):
        """Clean old entries from memory cache"""
        current_time = time.time()
        if current_time - self.last_cleanup < self.cache_cleanup_interval:
            return
        
        cutoff_time = current_time - BotDetectionConfig.SEQUENTIAL_WINDOW_SECONDS
        for identifier in list(self.memory_cache.keys()):
            # Remove old timestamps
            self.memory_cache[identifier] = [
                ts for ts in self.memory_cache[identifier] 
                if ts > cutoff_time
            ]
            # Remove empty entries
            if not self.memory_cache[identifier]:
                del self.memory_cache[identifier]
        
        self.last_cleanup = current_time
    
    async def detect_sequential_scanning(
        self, 
        identifier: str, 
        current_path: str
    ) -> bool:
        """
        Detect if client is making sequential requests too quickly
        (pattern of automated scraping)
        """
        try:
            current_time = time.time()
            window_start = current_time - BotDetectionConfig.SEQUENTIAL_WINDOW_SECONDS
            
            if self.redis:
                # Use Redis for distributed tracking
                key = f"bot_detect:{identifier}"
                
                # Remove old entries
                await self.redis.zremrangebyscore(key, 0, window_start)
                
                # Get recent requests
                request_times = await self.redis.zrange(key, 0, -1, withscores=True)
                
                # Add current request
                await self.redis.zadd(key, {str(current_time): current_time})
                await self.redis.expire(key, int(BotDetectionConfig.SEQUENTIAL_WINDOW_SECONDS) + 60)
                
                # Check request count
                if len(request_times) >= BotDetectionConfig.SEQUENTIAL_REQUEST_THRESHOLD:
                    return True
                
                # Check request interval (too fast = bot)
                if len(request_times) > 0:
                    last_request_time = request_times[-1][1]
                    interval_ms = (current_time - last_request_time) * 1000
                    if interval_ms < BotDetectionConfig.MIN_REQUEST_INTERVAL_MS:
                        self.logger.warning(
                            f"Suspicious request interval: {interval_ms}ms for {identifier}"
                        )
                        return True
            else:
                # Fallback to memory cache
                self._cleanup_memory_cache()
                
                if identifier not in self.memory_cache:
                    self.memory_cache[identifier] = []
                
                # Filter to window
                self.memory_cache[identifier] = [
                    ts for ts in self.memory_cache[identifier]
                    if ts > window_start
                ]
                
                # Check count
                if len(self.memory_cache[identifier]) >= BotDetectionConfig.SEQUENTIAL_REQUEST_THRESHOLD:
                    return True
                
                # Check interval
                if self.memory_cache[identifier]:
                    last_time = self.memory_cache[identifier][-1]
                    interval_ms = (current_time - last_time) * 1000
                    if interval_ms < BotDetectionConfig.MIN_REQUEST_INTERVAL_MS:
                        return True
                
                # Add current request
                self.memory_cache[identifier].append(current_time)
            
            return False
            
        except Exception as e:
            self.logger.error(f"Bot detection error for {identifier}: {e}")
            # Fail open
            return False


class BotDetectionMiddleware(BaseHTTPMiddleware):
    """Middleware to detect and block bots"""
    
    def __init__(self, app, redis_available_checker=None, strict_mode: bool = False):
        super().__init__(app)
        self.redis_available_checker = redis_available_checker
        self.strict_mode = strict_mode  # If True, block more aggressively
        self.logger = logging.getLogger(__name__)
        self.bot_detector = None
    
    async def _get_bot_detector(self):
        """Lazy load bot detector"""
        if self.bot_detector is None:
            try:
                if self.redis_available_checker and self.redis_available_checker():
                    from common.cache.redis_config import get_redis_client
                    redis_client = await get_redis_client()
                    self.bot_detector = BotDetector(redis_client)
                else:
                    # Use memory-only bot detector
                    self.bot_detector = BotDetector(None)
            except Exception as e:
                self.logger.warning(f"Could not initialize bot detector with Redis: {e}")
                self.bot_detector = BotDetector(None)
        return self.bot_detector
    
    def _get_client_identifier(self, request: Request) -> str:
        """Get unique identifier for the client"""
        # Use IP address for bot detection
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"
        
        return f"ip:{client_ip}"
    
    def _should_skip_bot_detection(self, request: Request) -> bool:
        """Determine if bot detection should be skipped"""
        path = request.url.path
        
        # Skip health checks and docs
        if path in ["/", "/health", "/docs", "/redoc", "/openapi.json"]:
            return True
        
        # Only skip user profile and auth endpoints (reduce false positives for legitimate users)
        # Keep bot detection for /manage endpoints as compromised accounts could abuse these
        if path.startswith("/user") or path.startswith("/auth"):
            return True
        
        return False
    
    async def dispatch(self, request: Request, call_next):
        """Process request with bot detection"""
        
        try:
            # Skip bot detection for certain endpoints
            if self._should_skip_bot_detection(request):
                return await call_next(request)
            
            user_agent = request.headers.get("User-Agent", "")
            path = request.url.path
            
            # Check if user is authenticated (from AuthContextMiddleware)
            is_authenticated = hasattr(request.state, 'user_context') and request.state.user_context is not None
            
            # Check 1: Blocked User-Agent
            if BotDetectionConfig.is_blocked_user_agent(user_agent):
                # For authenticated users, log but allow (they might be using API clients)
                # For unauthenticated, block entirely
                if is_authenticated:
                    user_id = request.state.user_context.get('user_id', 'unknown')
                    self.logger.warning(
                        f"Suspicious user-agent from authenticated user {user_id}: {user_agent}"
                    )
                    # Allow request to continue for authenticated users
                else:
                    self.logger.warning(
                        f"Blocked bot user-agent: {user_agent} from {request.client.host if request.client else 'unknown'}"
                    )
                    return JSONResponse(
                        status_code=403,
                        content={
                            "error": "forbidden",
                            "message": "Automated access is not permitted. Please use a web browser."
                        }
                    )
            
            # Check 2: Suspicious path patterns (block for all users - security scanning)
            if BotDetectionConfig.is_suspicious_path(path):
                if is_authenticated:
                    user_id = request.state.user_context.get('user_id', 'unknown')
                    self.logger.warning(
                        f"Suspicious path access from authenticated user {user_id}: {path}"
                    )
                else:
                    self.logger.warning(
                        f"Suspicious path access: {path} from {request.client.host if request.client else 'unknown'}"
                    )
                return JSONResponse(
                    status_code=404,
                    content={
                        "error": "not_found",
                        "message": "The requested resource was not found."
                    }
                )
            
            # Check 3: Sequential scanning detection
            # Use configurable exclusion list instead of hardcoded logic
            if BotDetectionConfig.should_check_sequential_scanning(path):
                bot_detector = await self._get_bot_detector()
                identifier = self._get_client_identifier(request)
                
                is_scanning = await bot_detector.detect_sequential_scanning(
                    identifier, 
                    path
                )
                
                if is_scanning:
                    self.logger.warning(
                        f"Sequential scanning detected from {identifier} on {path}"
                    )
                    # In strict mode, block. Otherwise, just log
                    if self.strict_mode:
                        return JSONResponse(
                            status_code=429,
                            content={
                                "error": "too_many_requests",
                                "message": "Request rate too high. Please slow down.",
                                "retry_after": BotDetectionConfig.SEQUENTIAL_WINDOW_SECONDS
                            },
                            headers={
                                "Retry-After": str(BotDetectionConfig.SEQUENTIAL_WINDOW_SECONDS)
                            }
                        )
            
            # Process request
            return await call_next(request)
            
        except Exception as e:
            # If anything fails in bot detection, fail open (allow request)
            self.logger.error(f"Bot detection error: {e}", exc_info=True)
            return await call_next(request)
