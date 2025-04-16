# app/models/auth.py
from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime, timezone
from sqlalchemy.dialects.postgresql import JSONB

from common.sqlalchemy.base_class import Base  

# User model
class User(Base):
    __tablename__   = "users"
    __table_args__  = (
        UniqueConstraint('email', name='uq_users_users'),
        {'schema': 'users'}
    )
    
    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    name                = Column(String(255)            , nullable=True)
    email               = Column(String(255)            , nullable=False)
    is_email_verified   = Column(Boolean                , nullable=False, default=False)
    email_verified_dt   = Column(DateTime(timezone=True), nullable=True)
    image               = Column(String(255)            , nullable=True)
    password            = Column(String(255)            , nullable=True)  # For storing hashed passwords
    
    # Automatically add created_at/updated_at with timezone
    created_at          = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at          = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), 
                                onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    accounts            = relationship("Account"            , back_populates="user", cascade="all, delete-orphan")
    sessions            = relationship("Session"            , back_populates="user", cascade="all, delete-orphan")
    verification_tokens = relationship("VerificationToken"  , back_populates="user", cascade="all, delete-orphan")


#  Account model (for OAuth providers)
class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint('provider', 'provider_account_id', name='uq_users_accounts'),
        {'schema': 'users'}
    )
    
    id                  = Column(BigInteger , primary_key=True, autoincrement=True)
    user_id             = Column(BigInteger , ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    type                = Column(String(255), nullable=False)  # oauth, email, etc.
    provider            = Column(String(255), nullable=False)  # google, github, etc.
    provider_account_id = Column(String(255), nullable=False)
    refresh_token       = Column(Text       , nullable=True)
    access_token        = Column(Text       , nullable=True)
    expires_at          = Column(Integer    , nullable=True)
    token_type          = Column(String(255), nullable=True)
    scope               = Column(String(255), nullable=True)
    id_token            = Column(Text       , nullable=True)
    session_state       = Column(String(255), nullable=True)
    
    # Automatically add created_at/updated_at with timezone
    created_at          = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at          = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), 
                                onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationship
    user = relationship("User", back_populates="accounts")


# Session model
class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        UniqueConstraint('session_token', name='uq_users_sessions'),
        {'schema': 'users'}
    )
    
    id              = Column(BigInteger             , primary_key=True, autoincrement=True)
    user_id         = Column(BigInteger             , ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    expires         = Column(DateTime(timezone=True), nullable=False)
    session_token   = Column(String(255)            , nullable=False)
    
    # Automatically add created_at/updated_at with timezone
    created_at      = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at      = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), 
                            onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationship
    user            = relationship("User", back_populates="sessions")


# Verification Token model (for email verification)
class VerificationToken(Base):
    __tablename__ = "verification_tokens"
    __table_args__ = (
        UniqueConstraint('identifier', 'token', name='uq_users_verification_tokens'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger             , primary_key=True, autoincrement=True)
    identifier  = Column(String(255)            , nullable=False)  # Email address
    token       = Column(String(255)            , nullable=False)
    expires     = Column(DateTime(timezone=True), nullable=False)
    user_id     = Column(BigInteger             , ForeignKey("users.users.id", ondelete="CASCADE"), nullable=True)
    user_data   = Column(JSONB                  , nullable=True)  # Store temp user info like name, hashed password
    
    # Automatically add created_at/updated_at with timezone
    created_at  = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at  = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), 
                        onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    user        = relationship("User", back_populates="verification_tokens")



# OAuth state tokens model for CSRF protection
class OAuthState(Base):
    __tablename__ = "oauth_state"
    __table_args__  = (
        UniqueConstraint('state', name='uq_users_oauth_state'),
        {'schema': 'users'}
    )

    id              = Column(BigInteger                 , primary_key=True , autoincrement=True)
    state           = Column(String(64)                 , nullable=False)
    provider        = Column(String(50)                 , nullable=False)
    redirect_uri    = Column(String(512)                , nullable=False)
    expires         = Column(DateTime(timezone=True)    , nullable=False)