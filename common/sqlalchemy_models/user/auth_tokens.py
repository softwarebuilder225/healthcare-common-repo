"""
Authentication Token Models

Models for managing JWT token lifecycle, including blacklisting for security events.
"""

from sqlalchemy import Column, String, DateTime, BigInteger, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from common.sqlalchemy_models.base_class import Base


class BlacklistedToken(Base):
    """
    Model for tracking blacklisted JWT tokens
    
    Used for security events like password changes, logout all devices,
    and other scenarios where tokens need to be invalidated before expiration.
    """
    __tablename__ = "blacklisted_tokens"
    __table_args__ = {'schema': 'users'}
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    jti             = Column(String(255), nullable=False, unique=True)    # JWT token identifier (unique for each token)
    user_id         = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    blacklisted_at  = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    expires_at      = Column(DateTime(timezone=True), nullable=False)
    reason          = Column(String(100), nullable=True)
    token_type      = Column(String(20), nullable=True, default="access")
    device_info     = Column(Text, nullable=True)
    
    # Base model columns
    created_at      = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    created_by      = Column(BigInteger, nullable=True)
    updated_at      = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_by      = Column(BigInteger, nullable=True)
    
    # Relationship to user
    user = relationship("User", back_populates="blacklisted_tokens")


class TokenSession(Base):
    """
    Enhanced session model that tracks JWT token IDs
    
    This allows us to link sessions with specific JWT tokens for better
    token lifecycle management and security tracking.
    """
    __tablename__ = "token_sessions"
    __table_args__ = {'schema': 'users'}

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id             = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    access_jti          = Column(String(255), nullable=False, unique=True)
    refresh_jti         = Column(String(255), nullable=False, unique=True)
    expires_at          = Column(DateTime(timezone=True), nullable=False)
    refresh_expires_at  = Column(DateTime(timezone=True), nullable=False)    

    device_fingerprint  = Column(String(64), nullable=True)    
    ip_address          = Column(String(45), nullable=True)  # IPv6 max length
    user_agent          = Column(Text, nullable=True)

    is_active           = Column(String(20), nullable=False, default="active")  # active, revoked, expired
    revoked_at          = Column(DateTime(timezone=True), nullable=True)
    revoked_reason      = Column(String(100), nullable=True)

    # Base model columns
    created_at          = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    created_by          = Column(BigInteger, nullable=True)
    updated_at          = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_by          = Column(BigInteger, nullable=True)

    # Relationship to user
    user = relationship("User", back_populates="token_sessions")


class SecurityEvent(Base):
    """
    Model for tracking security events that affect token lifecycle
    
    Used for auditing and security monitoring.
    """
    __tablename__ = "security_events"
    __table_args__ = {'schema': 'users'}
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id             = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    event_type          = Column(String(50), nullable=False)  # password_change, logout_all, suspicious_login, etc.
    event_timestamp     = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    description         = Column(Text, nullable=True)
    ip_address          = Column(String(45), nullable=True)
    user_agent          = Column(Text, nullable=True)
    event_info          = Column(Text, nullable=True)  # Can store JSON string
    actions_taken       = Column(Text, nullable=True)
    severity            = Column(String(20), nullable=False, default="medium")  # low, medium, high, critical

    # Base model columns
    created_at          = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    created_by          = Column(BigInteger, nullable=True)
    updated_at          = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_by          = Column(BigInteger, nullable=True)

    user = relationship("User", back_populates="security_events")