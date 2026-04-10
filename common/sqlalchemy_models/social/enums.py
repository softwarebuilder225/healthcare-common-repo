"""
Enums for social media models.
"""

import enum


class EntityType(enum.Enum):
    """Entity types for polymorphic relationships"""
    USER = "user"
    ORG = "org"


class PostType(enum.Enum):
    """Types of posts in the clinical trial research network"""
    # General user posts
    GENERAL = "general"                             # General posts by all users
    UPDATE = "update"                               # Status updates
    ACHIEVEMENT = "achievement"                     # Milestones or achievements
    QUESTION = "question"                           # Questions to the community
    POLL = "poll"                                   # Polls for community feedback
    REPOST = "repost"                               # Repost of another post
    
    # Trial-related (Revenue driver)
    TRIAL_ANNOUNCEMENT = "trial_announcement"       # Trial announcements (main revenue)
    TRIAL_UPDATE = "trial_update"                   # Trial protocol/enrollment updates
    
    # Advertisements (Revenue driver)
    ADVERTISEMENT = "advertisement"                 # Paid ads by CROs, Sites, Sponsors
    
    # Highlights
    HIGHLIGHT = "highlight"                         # Featured/highlighted content
    PUBLICATION = "publication"                     # Research publications
    EVENT = "event"                       # Conference or event announcements
    
    # Kitsa official
    KITSA_ANNOUNCEMENT = "kitsa_announcement"       # Official posts from Kitsa

    # Site/Org profile showcase
    SITE_PROFILE = "site_profile"                   # Research site capabilities and track record

    # Other
    JOB_POSTING = "job_posting"                     # Job opportunities
    OTHER = "other"                                 # Other content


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
