from enum import Enum
from typing import Set, List, Dict, Optional


class RecruitmentStatus(str, Enum):
    """
    Clinical trial recruitment status values.
    These match the values used in ClinicalTrials.gov and CTGov clone database.
    """
    TERMINATED              = "TERMINATED"
    WITHDRAWN               = "WITHDRAWN"
    ENROLLING_BY_INVITATION = "ENROLLING_BY_INVITATION"
    RECRUITING              = "RECRUITING"
    ACTIVE_NOT_RECRUITING   = "ACTIVE_NOT_RECRUITING"
    SUSPENDED               = "SUSPENDED"
    COMPLETED               = "COMPLETED"
    AVAILABLE               = "AVAILABLE"
    NOT_YET_RECRUITING      = "NOT_YET_RECRUITING"


class StatusDisplayManager:
    """
    Manager for converting recruitment statuses to user-friendly display strings.
    Handles the mapping from database values to human-readable text.
    """
    
    # Mapping from database status to display string
    STATUS_DISPLAY_MAP: Dict[str, str] = {
        RecruitmentStatus.TERMINATED: "Terminated",
        RecruitmentStatus.WITHDRAWN: "Withdrawn", 
        RecruitmentStatus.ENROLLING_BY_INVITATION: "Enrolling by Invitation",
        RecruitmentStatus.RECRUITING: "Recruiting",
        RecruitmentStatus.ACTIVE_NOT_RECRUITING: "Active, Not Recruiting",
        RecruitmentStatus.SUSPENDED: "Suspended",
        RecruitmentStatus.COMPLETED: "Completed",
        RecruitmentStatus.AVAILABLE: "Available",
        RecruitmentStatus.NOT_YET_RECRUITING: "Not Yet Recruiting"
    }
    
    # Reverse mapping from display string to database value
    DISPLAY_TO_STATUS_MAP: Dict[str, str] = {
        display: status for status, display in STATUS_DISPLAY_MAP.items()
    }
    
    @classmethod
    def get_display_text(cls, status: str) -> str:
        """
        Convert a recruitment status to user-friendly display text.
        
        Args:
            status: The recruitment status (e.g., "NOT_YET_RECRUITING")
            
        Returns:
            User-friendly display text (e.g., "Not Yet Recruiting")
            For unknown statuses, returns a cleaned-up version or the original value
        """
        if not status:
            return status  # Return None, empty string as-is
        
        # Try exact match first
        if status in cls.STATUS_DISPLAY_MAP:
            return cls.STATUS_DISPLAY_MAP[status]
        
        # Try case-insensitive match (convert to uppercase)
        status_upper = status.upper()
        if status_upper in cls.STATUS_DISPLAY_MAP:
            return cls.STATUS_DISPLAY_MAP[status_upper]
        
        # For unknown statuses, try to make them more readable
        # Convert underscores to spaces and title case
        if '_' in status:
            cleaned = status.replace('_', ' ').title()
            return cleaned
        
        # If no underscores, just title case it
        if status.isupper():
            return status.title()
        
        # Last resort: return as-is
        return status
    
    @classmethod
    def get_status_from_display(cls, display_text: str) -> Optional[str]:
        """
        Convert display text back to recruitment status.
        
        Args:
            display_text: The display text (e.g., "Not Yet Recruiting")
            
        Returns:
            The recruitment status (e.g., "NOT_YET_RECRUITING") or None if not found
        """
        return cls.DISPLAY_TO_STATUS_MAP.get(display_text)
    
    @classmethod
    def is_known_status(cls, status: str) -> bool:
        """
        Check if a status is a known/recognized recruitment status.
        
        Args:
            status: The recruitment status to check
            
        Returns:
            True if the status is recognized, False otherwise
        """
        if not status:
            return False
        return status.upper() in cls.STATUS_DISPLAY_MAP
    
    @classmethod
    def get_all_display_options(cls) -> Dict[str, str]:
        """
        Get all status-to-display mappings.
        
        Returns:
            Dictionary mapping status values to display text
        """
        return cls.STATUS_DISPLAY_MAP.copy()
    
    @classmethod
    def get_display_options_for_type(cls, status_type: str) -> Dict[str, str]:
        """
        Get display options filtered by status type.
        
        Args:
            status_type: One of 'active', 'recruiting', 'completed', 'inactive'
            
        Returns:
            Dictionary mapping status values to display text for the specified type
        """
        filtered_statuses = SiteStatusManager.filter_statuses_by_type(
            list(cls.STATUS_DISPLAY_MAP.keys()), 
            status_type
        )
        return {status: cls.STATUS_DISPLAY_MAP[status] for status in filtered_statuses}


class SiteStatusManager:
    """
    Centralized manager for all site status-related constants and operations.
    Provides a single source of truth for status priorities, groupings, and validations.
    """
    
    # Status priority mapping (highest priority = index 0)
    STATUS_PRIORITY: List[str] = [
        RecruitmentStatus.RECRUITING,
        RecruitmentStatus.ENROLLING_BY_INVITATION,
        RecruitmentStatus.NOT_YET_RECRUITING,
        RecruitmentStatus.ACTIVE_NOT_RECRUITING,
        RecruitmentStatus.AVAILABLE,
        RecruitmentStatus.COMPLETED,
        RecruitmentStatus.SUSPENDED,
        RecruitmentStatus.WITHDRAWN,
        RecruitmentStatus.TERMINATED
    ]
    
    # Status groupings for business logic
    ACTIVE_STATUSES: Set[str] = {
        RecruitmentStatus.RECRUITING,
        RecruitmentStatus.NOT_YET_RECRUITING,
        RecruitmentStatus.AVAILABLE,
        RecruitmentStatus.ENROLLING_BY_INVITATION
    }
    
    RECRUITING_STATUSES: Set[str] = {
        RecruitmentStatus.RECRUITING,
        RecruitmentStatus.ENROLLING_BY_INVITATION
    }
    
    COMPLETED_STATUSES: Set[str] = {
        RecruitmentStatus.COMPLETED,
        RecruitmentStatus.TERMINATED,
        RecruitmentStatus.WITHDRAWN
    }
    
    INACTIVE_STATUSES: Set[str] = {
        RecruitmentStatus.SUSPENDED,
        RecruitmentStatus.TERMINATED,
        RecruitmentStatus.WITHDRAWN
    }
    
    # All valid recruitment statuses
    VALID_RECRUITMENT_STATUSES: Set[str] = set(RecruitmentStatus.__members__.values())
    
    # Status priority mapping for efficient lookups
    STATUS_PRIORITY_MAP: Dict[str, int] = {
        status: i for i, status in enumerate(STATUS_PRIORITY)
    }
    
    @classmethod
    def is_valid_status(cls, status: str) -> bool:
        """Check if a status is valid."""
        return status in cls.VALID_RECRUITMENT_STATUSES
    
    @classmethod
    def is_active_status(cls, status: str) -> bool:
        """Check if a status represents an active trial."""
        return status in cls.ACTIVE_STATUSES
    
    @classmethod
    def is_recruiting_status(cls, status: str) -> bool:
        """Check if a status represents an actively recruiting trial."""
        return status in cls.RECRUITING_STATUSES
    
    @classmethod
    def is_completed_status(cls, status: str) -> bool:
        """Check if a status represents a completed trial."""
        return status in cls.COMPLETED_STATUSES
    
    @classmethod
    def is_inactive_status(cls, status: str) -> bool:
        """Check if a status represents an inactive trial."""
        return status in cls.INACTIVE_STATUSES
    
    @classmethod
    def get_status_priority(cls, status: str) -> int:
        """
        Get the priority of a status (lower number = higher priority).
        Returns the length of STATUS_PRIORITY for unknown statuses.
        """
        return cls.STATUS_PRIORITY_MAP.get(status, len(cls.STATUS_PRIORITY))
    
    @classmethod
    def get_highest_priority_status(cls, statuses: List[str]) -> Optional[str]:
        """
        From a list of statuses, return the one with the highest priority.
        Returns None if the list is empty or contains only invalid statuses.
        """
        valid_statuses = [s for s in statuses if cls.is_valid_status(s)]
        if not valid_statuses:
            return None
        
        return min(valid_statuses, key=cls.get_status_priority)
    
    @classmethod
    def filter_statuses_by_type(cls, statuses: List[str], status_type: str) -> List[str]:
        """
        Filter a list of statuses by type.
        
        Args:
            statuses: List of status strings
            status_type: One of 'active', 'recruiting', 'completed', 'inactive'
            
        Returns:
            Filtered list of statuses
        """
        type_mapping = {
            'active': cls.ACTIVE_STATUSES,
            'recruiting': cls.RECRUITING_STATUSES,
            'completed': cls.COMPLETED_STATUSES,
            'inactive': cls.INACTIVE_STATUSES
        }
        
        if status_type not in type_mapping:
            raise ValueError(f"Invalid status_type: {status_type}")
        
        return [s for s in statuses if s in type_mapping[status_type]]
    
    @classmethod
    def count_statuses_by_type(cls, statuses: List[str]) -> Dict[str, int]:
        """
        Count statuses by type.
        
        Returns:
            Dictionary with counts for each status type
        """
        return {
            'active': len(cls.filter_statuses_by_type(statuses, 'active')),
            'recruiting': len(cls.filter_statuses_by_type(statuses, 'recruiting')),
            'completed': len(cls.filter_statuses_by_type(statuses, 'completed')),
            'inactive': len(cls.filter_statuses_by_type(statuses, 'inactive')),
            'total': len(statuses)
        }
    
    @classmethod
    def get_all_statuses_list(cls) -> List[str]:
        """Get all valid recruitment statuses as a list."""
        return list(cls.VALID_RECRUITMENT_STATUSES)
    
    @classmethod
    def get_status_groups(cls) -> Dict[str, Set[str]]:
        """Get all status groups as a dictionary."""
        return {
            'active': cls.ACTIVE_STATUSES,
            'recruiting': cls.RECRUITING_STATUSES,
            'completed': cls.COMPLETED_STATUSES,
            'inactive': cls.INACTIVE_STATUSES,
            'all': cls.VALID_RECRUITMENT_STATUSES
        }
    
    @classmethod
    def get_status_with_display(cls, status: str) -> Dict[str, str]:
        """
        Get both the status value and its display text.
        
        Args:
            status: The recruitment status
            
        Returns:
            Dictionary with 'value' and 'display' keys
        """
        return {
            'value': status,
            'display': StatusDisplayManager.get_display_text(status)
        }