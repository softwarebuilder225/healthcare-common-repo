from typing import Dict, Any, List, Set
from sqlalchemy import select

from common.db.dependencies import DBSession
from common.sqlalchemy_models.user.user import User
from common.sqlalchemy_models.user.org import Organization
from common.utils.config_settings import get_settings

# Get application settings
settings = get_settings()


async def _check_users_exist(db: DBSession, user_ids: List[int]) -> Set[int]:
    """
    Check which user IDs exist in the database.
    Returns a set of user IDs that were found.
    """
    if not user_ids:
        return set()
    
    users_query = select(User.id).where(User.id.in_(user_ids))
    result = await db.execute(users_query)
    return set(result.scalars().all())


async def _check_orgs_exist(db: DBSession, org_ids: List[int]) -> Set[int]:
    """
    Check which organization IDs exist in the database.
    Returns a set of org IDs that were found.
    """
    if not org_ids:
        return set()
    
    orgs_query = select(Organization.id).where(Organization.id.in_(org_ids))
    result = await db.execute(orgs_query)
    return set(result.scalars().all())


async def _get_user_details(db: DBSession, user_ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """
    Get user details for the given user IDs including profile and contact information
    """
    if not user_ids:
        return {}
    
    # Fetch all users, profiles, and contacts at once
    users_query = select(User).where(User.id.in_(user_ids))
    
    users_result = await db.execute(users_query)
    
    users = users_result.scalars().all()
    
    # Create mappings for quick lookup
    user_map = {user.id: user for user in users}
    
    # Build detailed user information dictionary
    user_details = {}
    for user_id in user_ids:
        user = user_map.get(user_id)
        
        if user:
            user_details[user_id] = {
                "name": user.name,
                "email": user.email,
                "profile_photo_thumbnail_url": (
                    settings.s3_key_to_datastore_url(user.profile_photo_thumbnail_url)
                    if user.profile_photo_thumbnail_url else None
                )
            }
        else:
            # Provide fallback for missing users
            user_details[user_id] = {
                "name": f"Unknown User ({user_id})",
                "email": None,
                "profile_photo_thumbnail_url": None
            }
    
    return user_details


async def _get_org_details(db: DBSession, org_ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """
    Get organization details for the given org IDs including profile information
    """
    if not org_ids:
        return {}
    
    # Fetch all organizations at once
    orgs_query = select(Organization).where(Organization.id.in_(org_ids))
    
    orgs_result = await db.execute(orgs_query)
    
    orgs = orgs_result.scalars().all()
    
    # Create mappings for quick lookup
    org_map = {org.id: org for org in orgs}
    
    # Build detailed organization information dictionary
    org_details = {}
    for org_id in org_ids:
        org = org_map.get(org_id)
        
        if org:
            org_details[org_id] = {
                "name": org.name,
                "profile_id": org.profile_id,
                "profile_photo_thumbnail_url": (
                    settings.s3_key_to_datastore_url(org.profile_photo_thumbnail_url)
                    if org.profile_photo_thumbnail_url else None
                )
            }
        else:
            # Provide fallback for missing organizations
            org_details[org_id] = {
                "name": f"Unknown Organization ({org_id})",
                "profile_id": None,
                "profile_photo_thumbnail_url": None
            }
    
    return org_details