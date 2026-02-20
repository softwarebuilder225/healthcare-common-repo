"""
Simple Permission Checker for Trial Hierarchy

Works with 5-level hierarchy:
Trial → Module → Deliverable → Section → Stage

Permission check is simple: just check at the current level!
"""

from typing import Optional, List, Literal
from sqlalchemy.orm import Session

from common.sqlalchemy_models.my_trials._main import (
    MyTrial,
    MyTrialModule,
    MyTrialDeliverable,
    MyTrialSection,
    MyTrialStage,
    MyTrialUserTrialAccess,
    MyTrialUserModuleAccess,
    MyTrialUserDeliverableAccess,
    MyTrialUserSectionAccess,
    MyTrialUserStageAccess,
    AccessLevel
)
from common.sqlalchemy_models.user import OrganizationMember


# Type for level names
LevelType = Literal["trial", "module", "deliverable", "section", "stage"]


class TrialPermissionChecker:
    """
    Simple permission checker - checks at the appropriate level
    """
    
    def __init__(self, db_session: Session):
        self.db = db_session
    
    def get_user_orgs(self, user_id: int) -> List[int]:
        """Get active organization IDs for user"""
        orgs = self.db.query(OrganizationMember.org_id).filter(
            OrganizationMember.user_id == user_id,
            OrganizationMember.is_active == True
        ).all()
        return [org[0] for org in orgs]
    
    def check_access(self, 
                     user_id: int,
                     level: LevelType,
                     level_id: int,
                     required_access: AccessLevel = AccessLevel.VIEW) -> bool:
        """
        Check if user has required access at specified level
        
        Args:
            user_id: User ID
            level: "trial", "module", "deliverable", "section", or "stage"
            level_id: ID of the entity at that level
            required_access: Minimum required access level
            
        Returns:
            True if user has access, False otherwise
        """
        # Get user's organizations
        org_ids = self.get_user_orgs(user_id)
        
        # Choose the right access table based on level
        access_table = {
            "trial": MyTrialUserTrialAccess,
            "module": MyTrialUserModuleAccess,
            "deliverable": MyTrialUserDeliverableAccess,
            "section": MyTrialUserSectionAccess,
            "stage": MyTrialUserStageAccess
        }[level]
        
        # ID column name
        id_column_name = f"{level}_id"
        id_column = getattr(access_table, id_column_name)
        
        # Query for access
        query = self.db.query(access_table).filter(
            id_column == level_id,
            access_table.is_active == True,
            access_table.user_id == user_id,
            access_table.org_id.in_(org_ids)
        )
        
        access_records = query.all()
        
        if not access_records:
            return False
        
        # Check if any record has required access level
        access_hierarchy = {
            AccessLevel.NONE: 0,
            AccessLevel.VIEW: 1,
            AccessLevel.EDIT: 2,
            AccessLevel.MANAGE: 3,
            AccessLevel.ADMIN: 4
        }
        
        required_level = access_hierarchy[required_access]
        
        for record in access_records:
            user_level = access_hierarchy.get(record.access_level, 0)
            if user_level >= required_level:
                return True
        
        return False
    
    def get_user_access_level(self, 
                              user_id: int,
                              level: LevelType,
                              level_id: int) -> Optional[AccessLevel]:
        """
        Get user's effective access level at specified level
        Returns highest access level from all matching records
        """
        org_ids = self.get_user_orgs(user_id)
        
        access_table = {
            "trial": MyTrialUserTrialAccess,
            "module": MyTrialUserModuleAccess,
            "deliverable": MyTrialUserDeliverableAccess,
            "section": MyTrialUserSectionAccess,
            "stage": MyTrialUserStageAccess
        }[level]
        
        id_column_name = f"{level}_id"
        id_column = getattr(access_table, id_column_name)
        
        query = self.db.query(access_table).filter(
            id_column == level_id,
            access_table.is_active == True,
            access_table.user_id == user_id,
            access_table.org_id.in_(org_ids)
        )
        
        access_records = query.all()
        
        if not access_records:
            return None
        
        # Return highest access level
        access_hierarchy = {
            AccessLevel.NONE: 0,
            AccessLevel.VIEW: 1,
            AccessLevel.EDIT: 2,
            AccessLevel.MANAGE: 3,
            AccessLevel.ADMIN: 4
        }
        
        highest = max(access_records, key=lambda x: access_hierarchy.get(x.access_level, 0))
        return highest.access_level
    
    def get_accessible_items(self,
                            user_id: int,
                            level: LevelType,
                            parent_level: Optional[LevelType] = None,
                            parent_id: Optional[int] = None) -> List:
        """
        Get all items at specified level that user has access to
        Optionally filter by parent
        
        Example:
            # Get all trials user can access
            trials = checker.get_accessible_items(user_id, "trial")
            
            # Get all modules in trial_id=5 that user can access
            modules = checker.get_accessible_items(user_id, "module", parent_level="trial", parent_id=5)
        """
        org_ids = self.get_user_orgs(user_id)
        
        # Entity table
        entity_table = {
            "trial": MyTrial,
            "module": MyTrialModule,
            "deliverable": MyTrialDeliverable,
            "section": MyTrialSection,
            "stage": MyTrialStage
        }[level]
        
        # Access table
        access_table = {
            "trial": MyTrialUserTrialAccess,
            "module": MyTrialUserModuleAccess,
            "deliverable": MyTrialUserDeliverableAccess,
            "section": MyTrialUserSectionAccess,
            "stage": MyTrialUserStageAccess
        }[level]
        
        # Build query
        query = self.db.query(entity_table).join(
            access_table,
            getattr(access_table, f"{level}_id") == entity_table.id
        ).filter(
            access_table.is_active == True,
            access_table.user_id == user_id,
            access_table.org_id.in_(org_ids)
        )
        
        # Filter by parent if specified
        if parent_level and parent_id is not None:
            parent_column = f"{parent_level}_id"
            if hasattr(entity_table, parent_column):
                query = query.filter(getattr(entity_table, parent_column) == parent_id)
        
        return query.distinct().all()
    
    def can_manage_permissions(self, user_id: int, level: LevelType, level_id: int) -> bool:
        """
        Check if user can manage permissions at this level
        Requires MANAGE or ADMIN access
        """
        access_level = self.get_user_access_level(user_id, level, level_id)
        return access_level in [AccessLevel.MANAGE, AccessLevel.ADMIN]
    
    def is_owner(self, user_id: int, trial_id: int) -> bool:
        """
        Check if user or their org is trial owner
        Only applicable at trial level
        """
        org_ids = self.get_user_orgs(user_id)
        
        owner_access = self.db.query(MyTrialUserTrialAccess).filter(
            MyTrialUserTrialAccess.trial_id == trial_id,
            MyTrialUserTrialAccess.is_owner == True,
            MyTrialUserTrialAccess.is_active == True,
            MyTrialUserTrialAccess.user_id == user_id,
            MyTrialUserTrialAccess.org_id.in_(org_ids)
        ).first()
        
        return owner_access is not None


# -------------------------------------------------------------------------
# Convenience Functions
# -------------------------------------------------------------------------

def check_access(db: Session, user_id: int, level: LevelType, level_id: int, 
                required_access: AccessLevel = AccessLevel.VIEW) -> bool:
    """Convenience function to check access"""
    checker = TrialPermissionChecker(db)
    return checker.check_access(user_id, level, level_id, required_access)


def get_user_trials(db: Session, user_id: int) -> List[MyTrial]:
    """Get all trials accessible to user"""
    checker = TrialPermissionChecker(db)
    return checker.get_accessible_items(user_id, "trial")


def get_user_modules(db: Session, user_id: int, trial_id: int) -> List[MyTrialModule]:
    """Get all modules in trial accessible to user"""
    checker = TrialPermissionChecker(db)
    return checker.get_accessible_items(user_id, "module", parent_level="trial", parent_id=trial_id)


def get_user_deliverables(db: Session, user_id: int, module_id: int) -> List[MyTrialDeliverable]:
    """Get all deliverables in module accessible to user"""
    checker = TrialPermissionChecker(db)
    return checker.get_accessible_items(user_id, "deliverable", parent_level="module", parent_id=module_id)


def get_user_sections(db: Session, user_id: int, deliverable_id: int) -> List[MyTrialSection]:
    """Get all sections in deliverable accessible to user"""
    checker = TrialPermissionChecker(db)
    return checker.get_accessible_items(user_id, "section", parent_level="deliverable", parent_id=deliverable_id)


def get_user_stages(db: Session, user_id: int, section_id: int) -> List[MyTrialStage]:
    """Get all stages in section accessible to user"""
    checker = TrialPermissionChecker(db)
    return checker.get_accessible_items(user_id, "stage", parent_level="section", parent_id=section_id)


# -------------------------------------------------------------------------
# Grant/Revoke Helper Functions
# -------------------------------------------------------------------------

def grant_access(db: Session,
                user_id: int,
                level: LevelType,
                level_id: int,
                access_level: AccessLevel,
                target_user_id: int,
                target_org_id: int,
                role: Optional[str] = None,
                granted_by: Optional[int] = None) -> bool:
    """
    Grant access to a user from an organization at specified level
    
    Args:
        user_id: User requesting the grant (must have MANAGE or ADMIN)
        level: Level to grant access at
        level_id: ID at that level
        access_level: Level of access to grant
        target_user_id: User to grant access to (required)
        target_org_id: Organization the user belongs to (required)
        role: Role description (optional)
        granted_by: User ID granting permission (optional, defaults to user_id)
    """
    checker = TrialPermissionChecker(db)
    
    # Check if user can manage permissions at this level
    if not checker.can_manage_permissions(user_id, level, level_id):
        return False
    
    # Get entity and access tables
    entity_table = {
        "trial": MyTrial,
        "module": MyTrialModule,
        "deliverable": MyTrialDeliverable,
        "section": MyTrialSection,
        "stage": MyTrialStage
    }[level]
    
    access_table = {
        "trial": MyTrialUserTrialAccess,
        "module": MyTrialUserModuleAccess,
        "deliverable": MyTrialUserDeliverableAccess,
        "section": MyTrialUserSectionAccess,
        "stage": MyTrialUserStageAccess
    }[level]
    
    # Fetch the entity to get ancestor IDs
    entity = db.query(entity_table).filter_by(id=level_id).first()
    if not entity:
        return False
    
    # Check if access already exists
    id_column_name = f"{level}_id"
    existing = db.query(access_table).filter(
        getattr(access_table, id_column_name) == level_id,
        access_table.user_id == target_user_id,
        access_table.org_id == target_org_id
    ).first()
    
    if existing:
        # Update existing
        existing.access_level = access_level
        existing.role = role
        existing.is_active = True
    else:
        # Build kwargs with all ancestor IDs
        kwargs = {
            id_column_name: level_id,
            'access_level': access_level,
            'user_id': target_user_id,
            'org_id': target_org_id,
            'role': role,
            'granted_by_user_id': granted_by or user_id,
            'is_active': True
        }
        
        # Add ancestor IDs from entity
        if level in ["module", "deliverable", "section", "stage"]:
            kwargs['trial_id'] = entity.trial_id
        if level in ["deliverable", "section", "stage"]:
            kwargs['module_id'] = entity.module_id
        if level in ["section", "stage"]:
            kwargs['deliverable_id'] = entity.deliverable_id
        if level == "stage":
            kwargs['section_id'] = entity.section_id
        
        new_access = access_table(**kwargs)
        db.add(new_access)
    
    db.commit()
    return True


def revoke_access(db: Session,
                 user_id: int,
                 level: LevelType,
                 level_id: int,
                 target_user_id: int,
                 target_org_id: int) -> bool:
    """Revoke access from a user in an organization"""
    checker = TrialPermissionChecker(db)
    
    # Check if user can manage permissions
    if not checker.can_manage_permissions(user_id, level, level_id):
        return False
    
    # Get access table
    access_table = {
        "trial": MyTrialUserTrialAccess,
        "module": MyTrialUserModuleAccess,
        "deliverable": MyTrialUserDeliverableAccess,
        "section": MyTrialUserSectionAccess,
        "stage": MyTrialUserStageAccess
    }[level]
    
    # Find and deactivate access
    id_column_name = f"{level}_id"
    access_record = db.query(access_table).filter(
        getattr(access_table, id_column_name) == level_id,
        access_table.user_id == target_user_id,
        access_table.org_id == target_org_id
    ).first()
    
    if access_record:
        access_record.is_active = False
        db.commit()
        return True
    
    return False


# -------------------------------------------------------------------------
# Convenience Functions Using Ancestor IDs
# -------------------------------------------------------------------------

def revoke_all_trial_access(db: Session, user_id: int, trial_id: int, 
                            target_user_id: Optional[int] = None,
                            target_org_id: Optional[int] = None) -> bool:
    """
    Revoke all access to a trial across all levels
    Uses ancestor IDs for efficient bulk operation
    
    If target_user_id and target_org_id are provided, revokes only that specific user's access.
    If not provided, revokes all access to the trial (use with caution!).
    """
    checker = TrialPermissionChecker(db)
    
    # Check if user can manage permissions at trial level
    if not checker.can_manage_permissions(user_id, "trial", trial_id):
        return False
    
    # Revoke at all levels using trial_id
    filter_conditions = [
        MyTrialUserTrialAccess.trial_id == trial_id,
        MyTrialUserModuleAccess.trial_id == trial_id,
        MyTrialUserDeliverableAccess.trial_id == trial_id,
        MyTrialUserSectionAccess.trial_id == trial_id,
        MyTrialUserStageAccess.trial_id == trial_id,
    ]
    
    for access_table in [MyTrialUserTrialAccess, MyTrialUserModuleAccess, MyTrialUserDeliverableAccess, 
                         MyTrialUserSectionAccess, MyTrialUserStageAccess]:
        query = db.query(access_table).filter(access_table.trial_id == trial_id)
        
        if target_user_id:
            query = query.filter(access_table.user_id == target_user_id)
        if target_org_id:
            query = query.filter(access_table.org_id == target_org_id)
        
        query.update({"is_active": False})
    
    db.commit()
    return True


def get_trial_deliverables(db: Session, trial_id: int) -> List[MyTrialDeliverable]:
    """Get all deliverables in a trial directly (no joins needed!)"""
    return db.query(MyTrialDeliverable).filter_by(trial_id=trial_id, is_active=True).all()


def get_trial_sections(db: Session, trial_id: int) -> List[MyTrialSection]:
    """Get all sections in a trial directly (no joins needed!)"""
    return db.query(MyTrialSection).filter_by(trial_id=trial_id, is_active=True).all()


def get_module_sections(db: Session, module_id: int) -> List[MyTrialSection]:
    """Get all sections in a module directly (no joins needed!)"""
    return db.query(MyTrialSection).filter_by(module_id=module_id, is_active=True).all()


def get_module_stages(db: Session, module_id: int) -> List[MyTrialStage]:
    """Get all stages in a module directly (no joins needed!)"""
    return db.query(MyTrialStage).filter_by(module_id=module_id, is_active=True).all()
