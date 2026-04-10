"""
Social media models for clinical trial research network.
Includes posts, follows, likes, comments, and related entities.
"""

from sqlalchemy import (
    Column, String, Boolean, Integer, BigInteger,
    ForeignKey, Text, DateTime, UniqueConstraint, Enum
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.sql import func, text
from datetime import datetime, timezone

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.social.enums import EntityType, PostType, VisibilityType, CommentStatus


# ============================================================================
# POST MODELS
# ============================================================================

class Post(Base):
    """
    Post model supporting content from both users and organizations.
    Uses polymorphic relationships for flexible poster types.
    """
    __tablename__ = "posts"
    __table_args__ = (
        {'schema': 'social'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    post_uq_id = Column(String(50), unique=True, nullable=False, index=True)  # Unique ID for public sharing URLs
    
    # Poster information
    user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete='CASCADE'), nullable=False)
    organization_id = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=True)  # NULL = personal post, NOT NULL = org post
    
    # Repost reference (for post_type = REPOST)
    parent_post_id = Column(BigInteger, ForeignKey('social.posts.id', ondelete='CASCADE'), nullable=True)  # References original post if this is a repost
    
    # Content
    content = Column(Text, nullable=False)
    post_type = Column(Enum(PostType, values_callable=lambda x: [e.value for e in x], schema='social'), nullable=False, default=PostType.UPDATE)
    visibility = Column(Enum(VisibilityType, values_callable=lambda x: [e.value for e in x], schema='social'), nullable=False, default=VisibilityType.PUBLIC)
    
    # Tags and additional data
    tags = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    post_metadata = Column(JSONB, server_default=text("'{}'::jsonb"))  # Flexible storage for post-specific data
    
    # Engagement metrics (denormalized for performance)
    like_count = Column(Integer, default=0, nullable=False)
    comment_count = Column(Integer, default=0, nullable=False)
    repost_count = Column(Integer, default=0, nullable=False)
    view_count = Column(Integer, default=0, nullable=False)
    
    # Edit and delete tracking
    is_edited = Column(Boolean, default=False, nullable=False)
    edited_at = Column(DateTime(timezone=True), nullable=True)
    is_deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    media = relationship("PostMedia", back_populates="post", cascade="all, delete-orphan", passive_deletes=True)
    likes = relationship("Like", back_populates="post", cascade="all, delete-orphan", passive_deletes=True)
    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan", passive_deletes=True)
    bookmarks = relationship("Bookmark", back_populates="post", cascade="all, delete-orphan", passive_deletes=True)
    
    def __repr__(self):
        org_info = f", org_id={self.organization_id}" if self.organization_id else ""
        return f"<Post(id={self.id}, user_id={self.user_id}{org_info}, type='{self.post_type.value}')>"


class PostMedia(Base):
    """
    Media and document attachments for posts.
    Supports images, videos, PDFs, protocols, ICFs, and other documents.
    """
    __tablename__ = "post_media"
    __table_args__ = (
        UniqueConstraint('post_id', 'media_original_url', name='uq_social_post_media'),
        {'schema': 'social'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    post_id = Column(BigInteger, ForeignKey('social.posts.id', ondelete='CASCADE'), nullable=False)
    
    # Media/Document type: image, video, document, pdf, protocol, icf, publication, etc.
    media_type = Column(String(50), nullable=False)
    filename = Column(String(255))  # Original filename, especially important for documents
    
    # Display URLs (for images/videos)
    media_original_url = Column(String(512), nullable=False)
    media_thumbnail_url = Column(String(512))
    media_medium_url = Column(String(512))
    
    # Optional metadata
    title = Column(String(255))
    description = Column(Text)
    alt_text = Column(String(255))  # For accessibility
    media_order = Column(Integer, default=0)
    
    # File information (common to all types)
    file_size = Column(BigInteger)  # In bytes
    mime_type = Column(String(100))
    
    # Image/Video specific fields
    width = Column(Integer)
    height = Column(Integer)
    duration = Column(Integer)  # For videos, in seconds
    

    # Relationship
    post = relationship("Post", back_populates="media", passive_deletes=True)
    
    def __repr__(self):
        return f"<PostMedia(id={self.id}, post_id={self.post_id}, type='{self.media_type}', filename='{self.filename}')>"


# ============================================================================
# FOLLOW MODEL
# ============================================================================

class Follow(Base):
    """
    Follow model with explicit foreign keys for better performance and integrity.
    Supports: user→user, user→org relationships only.
    Only users can follow (not organizations).
    """
    __tablename__ = "follows"
    __table_args__ = (
        UniqueConstraint(
            'follower_user_id', 'following_user_id', 'following_org_id',
            name='uq_social_follows'
        ),
        {'schema': 'social'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Follower (who is following) - must be a user
    follower_user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete='CASCADE'), nullable=False)
    
    # Following (who is being followed) - can be user or org
    following_user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete='CASCADE'), nullable=True)
    following_org_id = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=True)
    
    def __repr__(self):
        following = f"user:{self.following_user_id}" if self.following_user_id else f"org:{self.following_org_id}"
        return f"<Follow(id={self.id}, user:{self.follower_user_id} → {following})>"


# ============================================================================
# LIKE MODEL
# ============================================================================

class Like(Base):
    """
    Like model for tracking user engagement with posts.
    Only users can like posts.
    """
    __tablename__ = "likes"
    __table_args__ = (
        # Unique constraint to prevent duplicate likes
        UniqueConstraint('user_id', 'post_id', name='uq_social_likes'),
        {'schema': 'social'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # User who liked the post
    user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete='CASCADE'), nullable=False)
    
    # Post that was liked
    post_id = Column(BigInteger, ForeignKey('social.posts.id', ondelete='CASCADE'), nullable=False)
    
    # Relationships
    post = relationship("Post", back_populates="likes", passive_deletes=True)
    
    def __repr__(self):
        return f"<Like(id={self.id}, user_id={self.user_id}, post_id={self.post_id})>"


# ============================================================================
# COMMENT MODEL
# ============================================================================

class Comment(Base):
    """
    Comment model for post discussions.
    Supports threaded comments (replies to comments).
    Only users can comment (not organizations).
    """
    __tablename__ = "comments"
    __table_args__ = (
        {'schema': 'social'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Post being commented on
    post_id = Column(BigInteger, ForeignKey('social.posts.id', ondelete='CASCADE'), nullable=False)
    
    # User who made the comment
    user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete='CASCADE'), nullable=False)
    
    # Parent comment for threading (nullable for top-level comments)
    parent_comment_id = Column(BigInteger, ForeignKey('social.comments.id', ondelete='CASCADE'), nullable=True)
    
    # Content
    content = Column(Text, nullable=False)
    
    # Engagement metrics
    like_count = Column(Integer, default=0, nullable=False)
    reply_count = Column(Integer, default=0, nullable=False)
    
    # Status and tracking
    status = Column(Enum(CommentStatus, values_callable=lambda x: [e.value for e in x], schema='social'), nullable=False, default=CommentStatus.ACTIVE)
    is_edited = Column(Boolean, default=False, nullable=False)
    edited_at = Column(DateTime(timezone=True), nullable=True)
    is_deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    
    # Optional additional data (e.g., mentions, attachments)
    comment_metadata = Column(JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationships
    post = relationship("Post", back_populates="comments", passive_deletes=True)
    
    # Self-referential relationship for threading
    # Note: No cascade delete - replies are preserved when parent is deleted (soft delete)
    replies = relationship("Comment", backref="parent_comment", remote_side=[id], passive_deletes=True)
    
    def __repr__(self):
        return f"<Comment(id={self.id}, post_id={self.post_id}, user_id={self.user_id})>"


# ============================================================================
# BOOKMARK MODEL
# ============================================================================

class Bookmark(Base):
    """
    Bookmark model for saving posts for later reference.
    Only users can bookmark posts (not organizations).
    """
    __tablename__ = "bookmarks"
    __table_args__ = (
        # Unique constraint to prevent duplicate bookmarks
        UniqueConstraint('user_id', 'post_id', name='uq_social_bookmarks'),
        {'schema': 'social'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    # User who bookmarked the post
    user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete='CASCADE'), nullable=False)

    # Post that was bookmarked
    post_id = Column(BigInteger, ForeignKey('social.posts.id', ondelete='CASCADE'), nullable=False)

    tags    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))

    # Relationships
    post = relationship("Post", back_populates="bookmarks", passive_deletes=True)

    def __repr__(self):
        return f"<Bookmark(id={self.id}, user_id={self.user_id}, post_id={self.post_id})>"


# ============================================================================
# POST TEMPLATE MODEL
# ============================================================================

class PostTemplate(Base):
    """
    Admin-defined templates that drive the dynamic post creation UI.
    A template is an ordered list of typed UX blocks stored as JSONB.
    Posts created from a template freeze a snapshot of the template into
    post_metadata so historical posts are unaffected by future template edits.
    """
    __tablename__ = "post_templates"
    __table_args__ = (
        {'schema': 'social'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    template_uq_id = Column(String(100), unique=True, nullable=False, index=True)

    # Identity
    name        = Column(String(255), nullable=False)
    slug        = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    icon        = Column(String(100), nullable=True)               # lucide icon name

    # Block definitions (ordered list of PostBlockDefinition objects)
    blocks = Column(JSONB, server_default=text("'[]'::jsonb"), nullable=False)

    # Flags
    is_system  = Column(Boolean, default=False, nullable=False)   # pinned shortcut in CreatePost
    is_active  = Column(Boolean, default=True,  nullable=False)   # visible in UI
    is_deleted = Column(Boolean, default=False, nullable=False)   # soft delete

    def __repr__(self):
        return f"<PostTemplate(id={self.id}, slug='{self.slug}', active={self.is_active})>"
