"""
Enums for social media models.
"""

import enum


class EntityType(enum.Enum):
    """Entity types for polymorphic relationships"""
    USER = "user"
    ORG = "org"


class VisibilityType(enum.Enum):
    """Visibility levels for posts"""
    PUBLIC = "public"               # Visible to everyone
    NETWORK = "network"             # Visible to connections only
    ORGANIZATION = "organization"   # Visible to organization members only
    PRIVATE = "private"             # Private/draft


class CommentStatus(enum.Enum):
    """Status of comments"""
    ACTIVE = "active"
    EDITED = "edited"
    DELETED = "deleted"
    FLAGGED = "flagged"
