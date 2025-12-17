"""
Social media module for clinical trial research network.
Includes posts, follows, likes, comments, and related entities.
"""

from common.sqlalchemy_models.social.enums import (
    EntityType,
    PostType,
    VisibilityType,
    CommentStatus
)

from common.sqlalchemy_models.social.social_media import (
    Post,
    PostMedia,
    Follow,
    Like,
    Comment
)

__all__ = [
    # Enums
    "EntityType",
    "PostType",
    "VisibilityType",
    "CommentStatus",
    
    # Post models
    "Post",
    "PostMedia",
    
    # Interaction models
    "Follow",
    "Like",
    "Comment",
]
