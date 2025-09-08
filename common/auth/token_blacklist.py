"""
Token Blacklist Service

Provides token blacklisting functionality for security events like password changes,
logout all devices, and account compromise scenarios.
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List
from sqlalchemy import select, delete

from common.db.dependencies import DBSession
from common.sqlalchemy_models.user.auth_tokens import BlacklistedToken, TokenSession, SecurityEvent

logger = logging.getLogger(__name__)

class TokenBlacklistService:
    """
    Service for managing JWT token blacklisting
    
    This service handles:
    - Adding tokens to blacklist
    - Checking if tokens are blacklisted
    - Cleaning up expired blacklist entries
    - Blacklisting all tokens for a user
    """
    
    def __init__(self, db: DBSession):
        self.db = db
    
    async def blacklist_token(
        self, 
        jti: str, 
        user_id: int, 
        expires_at: datetime, 
        reason: str = "manual_revocation",
        token_type: str = "access",
        device_info: str = None
    ) -> bool:
        """
        Add a token to the blacklist
        
        Args:
            jti: JWT token ID
            user_id: User who owns the token
            expires_at: When the token would naturally expire
            reason: Why the token was blacklisted
            token_type: Type of token (access, refresh)
            device_info: Optional device information
            
        Returns:
            True if successfully blacklisted
        """
        try:
            # Check if already blacklisted
            existing = await self.db.execute(
                select(BlacklistedToken).where(BlacklistedToken.jti == jti)
            )
            if existing.scalars().first():
                logger.debug(f"Token {jti} already blacklisted")
                return True
            
            # Add to blacklist
            blacklisted_token = BlacklistedToken(
                jti=jti,
                user_id=user_id,
                expires_at=expires_at,
                reason=reason,
                token_type=token_type,
                device_info=device_info
            )
            
            self.db.add(blacklisted_token)
            await self.db.commit()
            
            # Log security event
            security_event = SecurityEvent(
                user_id=user_id,
                event_type="token_blacklisted",
                description=f"Token {jti} blacklisted due to: {reason}",
                actions_taken=f"token_{token_type}_blacklisted",
                severity="medium" if reason in ["manual_revocation", "logout"] else "high"
            )
            self.db.add(security_event)
            await self.db.commit()
            
            logger.info(f"Token {jti} blacklisted for user {user_id}, reason: {reason}")
            return True
            
        except Exception as e:
            logger.error(f"Error blacklisting token {jti}: {str(e)}")
            await self.db.rollback()
            return False
    
    async def is_blacklisted(self, jti: str) -> bool:
        """
        Check if a token is blacklisted
        
        Args:
            jti: JWT token ID
            
        Returns:
            True if token is blacklisted
        """
        try:
            result = await self.db.execute(
                select(BlacklistedToken).where(
                    BlacklistedToken.jti == jti,
                    BlacklistedToken.expires_at > datetime.now(timezone.utc)
                )
            )
            
            is_blacklisted = result.scalars().first() is not None
            
            if is_blacklisted:
                logger.debug(f"Token {jti} is blacklisted")
            
            return is_blacklisted
            
        except Exception as e:
            logger.error(f"Error checking blacklist for token {jti}: {str(e)}")
            # Fail safe - if we can't check blacklist, allow the token
            # This prevents database issues from breaking authentication
            return False
    
    async def blacklist_all_user_tokens(
        self, 
        user_id: int, 
        reason: str = "security_event",
        exclude_jti: Optional[str] = None
    ) -> int:
        """
        Blacklist all active tokens for a user
        
        This is used for security events like password changes where
        all existing sessions should be invalidated.
        
        Args:
            user_id: User whose tokens should be blacklisted
            reason: Why tokens are being blacklisted
            exclude_jti: Optional JTI to exclude (keep current session active)
            
        Returns:
            Number of tokens blacklisted
        """
        try:
            logger.info(f"Blacklisting all tokens for user {user_id}, reason: {reason}")
            
            # Strategy 1: Blacklist all active token sessions for this user
            active_sessions = await self.db.execute(
                select(TokenSession).where(
                    TokenSession.user_id == user_id,
                    TokenSession.is_active == "active",
                    TokenSession.expires_at > datetime.now(timezone.utc)
                )
            )
            
            sessions = active_sessions.scalars().all()
            tokens_blacklisted = 0
            
            for session in sessions:
                # Skip excluded JTI if specified
                if exclude_jti and (session.access_jti == exclude_jti or session.refresh_jti == exclude_jti):
                    continue
                
                # Blacklist access token
                access_blacklist = BlacklistedToken(
                    jti=session.access_jti,
                    user_id=user_id,
                    expires_at=session.expires_at,
                    reason=f"{reason}_access",
                    token_type="access"
                )
                self.db.add(access_blacklist)
                tokens_blacklisted += 1
                
                # Blacklist refresh token
                refresh_blacklist = BlacklistedToken(
                    jti=session.refresh_jti,
                    user_id=user_id,
                    expires_at=session.refresh_expires_at,
                    reason=f"{reason}_refresh",
                    token_type="refresh"
                )
                self.db.add(refresh_blacklist)
                tokens_blacklisted += 1
                
                # Mark session as revoked
                session.is_active = "revoked"
                session.revoked_at = datetime.now(timezone.utc)
                session.revoked_reason = reason
            
            # Strategy 2: Create a user-wide cutoff for any tokens not tracked in sessions
            cutoff_time = datetime.now(timezone.utc)
            user_cutoff_blacklist = BlacklistedToken(
                jti=f"user_{user_id}_cutoff_{int(cutoff_time.timestamp())}",
                user_id=user_id,
                expires_at=cutoff_time + timedelta(days=7),  # Match refresh token lifetime
                reason=f"{reason}_user_wide_cutoff",
                token_type="cutoff"
            )
            self.db.add(user_cutoff_blacklist)
            tokens_blacklisted += 1
            
            await self.db.commit()
            
            # Log security event
            security_event = SecurityEvent(
                user_id=user_id,
                event_type="all_tokens_invalidated",
                description=f"All user tokens invalidated due to: {reason}",
                actions_taken=f"blacklisted_{tokens_blacklisted}_tokens",
                severity="high"
            )
            self.db.add(security_event)
            await self.db.commit()
            
            logger.info(f"Blacklisted {tokens_blacklisted} tokens for user {user_id}")
            return tokens_blacklisted
            
        except Exception as e:
            logger.error(f"Error blacklisting user tokens for {user_id}: {str(e)}")
            await self.db.rollback()
            return 0
    
    async def cleanup_expired_tokens(self) -> int:
        """
        Remove expired tokens from blacklist to keep table size manageable
        
        Returns:
            Number of tokens removed
        """
        try:
            current_time = datetime.now(timezone.utc)
            
            # Delete tokens that have expired
            result = await self.db.execute(
                delete(BlacklistedToken).where(
                    BlacklistedToken.expires_at <= current_time
                )
            )
            
            deleted_count = result.rowcount
            await self.db.commit()
            
            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} expired blacklisted tokens")
            
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error cleaning up expired tokens: {str(e)}")
            await self.db.rollback()
            return 0
    
    async def get_user_blacklisted_tokens(self, user_id: int) -> List[dict]:
        """
        Get all blacklisted tokens for a user (for debugging/admin purposes)
        
        Args:
            user_id: User ID
            
        Returns:
            List of blacklisted token info
        """
        try:
            result = await self.db.execute(
                select(BlacklistedToken).where(
                    BlacklistedToken.user_id == user_id,
                    BlacklistedToken.expires_at > datetime.now(timezone.utc)
                ).order_by(BlacklistedToken.blacklisted_at.desc())
            )
            
            tokens = result.scalars().all()
            
            return [
                {
                    "jti": token.jti,
                    "blacklisted_at": token.blacklisted_at.isoformat(),
                    "expires_at": token.expires_at.isoformat(),
                    "reason": token.reason
                }
                for token in tokens
            ]
            
        except Exception as e:
            logger.error(f"Error getting blacklisted tokens for user {user_id}: {str(e)}")
            return []

# Utility functions for easy integration

async def blacklist_token(
    db: DBSession, 
    jti: str, 
    user_id: int, 
    expires_at: datetime, 
    reason: str = "manual",
    token_type: str = "access",
    device_info: str = None
):
    """Convenience function to blacklist a single token"""
    service = TokenBlacklistService(db)
    return await service.blacklist_token(jti, user_id, expires_at, reason, token_type, device_info)

async def is_token_blacklisted(db: DBSession, jti: str) -> bool:
    """Convenience function to check if token is blacklisted"""
    service = TokenBlacklistService(db)
    return await service.is_blacklisted(jti)

async def blacklist_all_user_tokens(db: DBSession, user_id: int, reason: str = "security_event"):
    """Convenience function to blacklist all user tokens"""
    service = TokenBlacklistService(db)
    return await service.blacklist_all_user_tokens(user_id, reason)

# Migration script for creating the blacklist table
"""
-- SQL migration for creating blacklisted_tokens table
CREATE TABLE blacklisted_tokens (
    id SERIAL PRIMARY KEY,
    jti VARCHAR(255) NOT NULL UNIQUE,
    user_id INTEGER NOT NULL,
    blacklisted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    reason VARCHAR(100),
    
    -- Indexes for performance
    CONSTRAINT idx_blacklisted_tokens_jti UNIQUE (jti),
    CONSTRAINT idx_blacklisted_tokens_user_id INDEX (user_id),
    CONSTRAINT idx_blacklisted_tokens_expires_at INDEX (expires_at)
);

-- Cleanup job (run periodically)
DELETE FROM blacklisted_tokens WHERE expires_at <= NOW();
"""

# Example usage in handlers:
"""
# In password change handler:
from common.auth.token_blacklist import blacklist_all_user_tokens

async def change_password_handler(password_data, db):
    # ... change password logic ...
    
    # Blacklist all existing tokens for security
    await blacklist_all_user_tokens(db, user_id, "password_change")
    
    # ... return response ...

# In authentication middleware:
from common.auth.token_blacklist import is_token_blacklisted

async def authenticate_request(request):
    # ... extract and decode token ...
    
    jti = payload.get("jti")
    if jti and await is_token_blacklisted(db, jti):
        raise AuthenticationError("Token has been revoked")
    
    # ... continue authentication ...
"""