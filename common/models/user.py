# app/models/auth.py
from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from common.models.base_class import Base  

# User model
class User(Base):
    __tablename__   = "users"
    __table_args__  = {'schema': 'users'}
    
    id              = Column(BigInteger     , primary_key=True, autoincrement=True)
    name            = Column(String(255)    , nullable=True)
    email           = Column(String(255)    , unique=True, index=True)
    email_verified  = Column(DateTime       , nullable=True)
    image           = Column(String(255)    , nullable=True)
    password        = Column(String(255)    , nullable=True)  # For storing hashed passwords
    
    
    # Relationships
    accounts = relationship("Account", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")


#  Account model (for OAuth providers)
class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint('provider', 'provider_account_id', name='provider_providerid_unique'),
        {'schema': 'users'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id             = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    type                = Column(String(255), nullable=False)  # oauth, email, etc.
    provider            = Column(String(255), nullable=False)  # google, github, etc.
    provider_account_id = Column(String(255), nullable=False)
    refresh_token       = Column(Text, nullable=True)
    access_token        = Column(Text, nullable=True)
    expires_at          = Column(Integer, nullable=True)
    token_type          = Column(String(255), nullable=True)
    scope               = Column(String(255), nullable=True)
    id_token            = Column(Text, nullable=True)
    session_state       = Column(String(255), nullable=True)
    
    # Relationship
    user = relationship("User", back_populates="accounts")

# Session model
class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = {'schema': 'users'}
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id         = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    expires         = Column(DateTime, nullable=False)
    session_token   = Column(String(255), unique=True, nullable=False)
    
    # Relationship
    user = relationship("User", back_populates="sessions")

# Verification Token model (for email verification)
class VerificationToken(Base):
    __tablename__ = "verification_tokens"
    __table_args__ = (
        UniqueConstraint('identifier', 'token', name='identifier_token_unique'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    identifier  = Column(String(255), nullable=False)  # Usually the user's email
    token       = Column(String(255), nullable=False)  # The verification token
    expires     = Column(DateTime, nullable=False)