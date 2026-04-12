import uuid

from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timezone

from common.sqlalchemy_models.base_class import Base

# -------------------------------------------------------------------------
# Imports for relationships
# -------------------------------------------------------------------------
from common.sqlalchemy_models.user.profile  import UserProfile, UserContact
from common.sqlalchemy_models.user.query    import QueryFeedback
# -------------------------------------------------------------------------


# User model
class User(Base):
    __tablename__   = "users"
    __table_args__  = (
        UniqueConstraint('email', name='uq_users_users'),
        UniqueConstraint('user_uq_id', name='uq_users_users_uq_id'),
        UniqueConstraint('profile_id', name='uq_users_users_profile_id'),
        {'schema': 'users'}
    )
    
    id                          = Column(BigInteger             , primary_key=True, autoincrement=True)
    user_uq_id                  = Column(String(255)            , nullable=False)
    profile_id                  = Column(String(255)            , nullable=False)
    name                        = Column(String(255)            , nullable=True)
    email                       = Column(String(255)            , nullable=False)
    is_email_verified           = Column(Boolean                , nullable=False, default=False)
    email_verified_dt           = Column(DateTime(timezone=True), nullable=True)
    image                       = Column(String(255)            , nullable=True)
    password                    = Column(String(255)            , nullable=True)  # For storing hashed passwords

    profile_photo_original_url   = Column(String(512))
    profile_photo_thumbnail_url  = Column(String(512))
    profile_photo_medium_url     = Column(String(512))
    qr_code_url                  = Column(String(512))

    # Relationships
    accounts                = relationship("Account"            , back_populates="user", cascade="all, delete-orphan")
    verification_tokens     = relationship("VerificationToken"  , back_populates="user", cascade="all, delete-orphan")
    organizations           = relationship("OrganizationMember" , back_populates="user")
    profile                 = relationship("UserProfile"        , back_populates="user", uselist=False, cascade="all, delete-orphan")
    contact                 = relationship("UserContact"        , back_populates="user", uselist=False, cascade="all, delete-orphan")
    password_reset_tokens   = relationship("PasswordResetToken" , back_populates="user", cascade="all, delete-orphan")
    query_feedback          = relationship("QueryFeedback"      , back_populates="user", uselist=False, cascade="all, delete-orphan")
    
    # Auth token relationships (back_populates defined in auth_tokens.py)
    blacklisted_tokens      = relationship("BlacklistedToken"   , back_populates="user", cascade="all, delete-orphan")
    token_sessions          = relationship("TokenSession"       , back_populates="user", cascade="all, delete-orphan")
    security_events         = relationship("SecurityEvent"      , back_populates="user", cascade="all, delete-orphan")

    # Relationships with My Trials
    conversations                = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")
    stage_content_associations   = relationship("StageContentAssociation", back_populates="user")
    locked_stages                = relationship("MyTrialStage", foreign_keys="[MyTrialStage.locked_by]", back_populates="locked_by_user")
    
    # Relationships with Site Curation
    site_curation_team_members   = relationship("SiteCurationTeamMember", back_populates="user", cascade="all, delete-orphan")

    # Relationships with User Data
    answer_registry_data = relationship("UserDataAnswerRegistry", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    
    @classmethod
    def generate_user_uq_id(cls):
        """Generate a unique user ID"""
        return f"ku-{uuid.uuid4().hex[:8]}"
    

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
    
    # Relationship
    user = relationship("User", back_populates="accounts")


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
    nonce           = Column(String(32)                 , nullable=True)  # For replay protection


# Password Reset Token model
class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        UniqueConstraint('token', name='uq_users_password_reset_tokens'),
        UniqueConstraint('user_id', name='uq_users_password_reset_tokens_user_id'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger             , primary_key=True, autoincrement=True)
    user_id     = Column(BigInteger             , ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    token       = Column(String(255)            , nullable=False)
    expires_at  = Column(DateTime(timezone=True), nullable=False)
    created_at  = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
    # Relationship
    user        = relationship("User", back_populates="password_reset_tokens")