from typing import Dict, Any, List
from sqlalchemy import select

from common.db.dependencies import DBSession
from common.sqlalchemy_models.user.user import User
from common.utils.config_settings import get_settings

# Get application settings
settings = get_settings()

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