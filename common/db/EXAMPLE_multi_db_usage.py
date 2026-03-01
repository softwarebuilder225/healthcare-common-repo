# Example usage file - not to be included in app
"""
HOW TO USE MULTI-DATABASE SUPPORT IN FASTAPI ROUTES AND WEBSOCKET HANDLERS

This file demonstrates how to use the multi-database session management
in your FastAPI REST routes and WebSocket handlers to access both website
and portal databases.

KEY PRINCIPLE: REST API and WebSocket use the SAME pattern and nomenclature.
When you change REST API, you change WebSocket the same way.
"""

from fastapi import APIRouter, HTTPException, WebSocket
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
import asyncio
import json

# Import the database type annotations (for REST API)
from common.db.multi_db_dependencies import WebsiteDB, PortalDB, DBSession

# Import direct session getter (for WebSocket)
from common.db.multi_db_session import get_multi_db_session

router = APIRouter()


# ============================================================================
# EXAMPLE 1: Using default database (website) - backward compatible
# ============================================================================
@router.get("/users-default")
async def get_users_default(db: DBSession):
    """
    Uses default database (website) for backward compatibility.
    Existing routes don't need to change.
    """
    from common.sqlalchemy_models.user_model import User
    
    result = await db.execute(select(User))
    users = result.scalars().all()
    return {"users": [{"id": u.id, "email": u.email} for u in users]}


# ============================================================================
# EXAMPLE 2: Explicitly using website database
# ============================================================================
@router.get("/website-users")
async def get_website_users(db: WebsiteDB):
    """
    Explicitly connect to website database.
    Type hint 'WebsiteDB' automatically injects website database session.
    """
    from common.sqlalchemy_models.user_model import User
    
    result = await db.execute(select(User))
    users = result.scalars().all()
    return {"database": "website", "users": [{"id": u.id, "email": u.email} for u in users]}


# ============================================================================
# EXAMPLE 3: Explicitly using portal database
# ============================================================================
@router.get("/portal-users")
async def get_portal_users(db: PortalDB):
    """
    Explicitly connect to portal database.
    Type hint 'PortalDB' automatically injects portal database session.
    """
    from common.sqlalchemy_models.user_model import User
    
    result = await db.execute(select(User))
    users = result.scalars().all()
    return {"database": "portal", "users": [{"id": u.id, "email": u.email} for u in users]}


# ============================================================================
# EXAMPLE 4: Using BOTH databases in same route
# ============================================================================
@router.post("/sync-user/{user_id}")
async def sync_user(
    user_id: int,
    website_db: WebsiteDB,
    portal_db: PortalDB
):
    """
    Access both databases in the same route.
    This is useful for data synchronization operations.
    """
    from common.sqlalchemy_models.user_model import User
    from common.sqlalchemy_models.organization_model import Organization
    
    # Get user from website database
    result = await website_db.execute(
        select(User).where(User.id == user_id)
    )
    website_user = result.scalar_one_or_none()
    
    if not website_user:
        raise HTTPException(status_code=404, detail="User not found in website database")
    
    # Check if user exists in portal database
    result = await portal_db.execute(
        select(User).where(User.id == user_id)
    )
    portal_user = result.scalar_one_or_none()
    
    if portal_user:
        # Update existing user in portal
        portal_user.email = website_user.email
        portal_user.first_name = website_user.first_name
        portal_user.last_name = website_user.last_name
        await portal_db.commit()
        action = "updated"
    else:
        # Create new user in portal
        new_user = User(
            id=website_user.id,
            email=website_user.email,
            first_name=website_user.first_name,
            last_name=website_user.last_name
        )
        portal_db.add(new_user)
        await portal_db.commit()
        action = "created"
    
    return {
        "status": "success",
        "action": action,
        "user_id": user_id,
        "source": "website",
        "target": "portal"
    }


# ============================================================================
# EXAMPLE 5: Using context manager for manual session management
# ============================================================================
@router.get("/manual-session-example")
async def manual_session_example():
    """
    If you need manual control over sessions (not using dependency injection),
    you can use the context manager directly.
    """
    from common.db.multi_db_session import get_multi_db_session
    from common.sqlalchemy_models.user_model import User
    
    # Manual website session
    async with get_multi_db_session("website") as website_session:
        result = await website_session.execute(select(User).limit(5))
        website_users = result.scalars().all()
    
    # Manual portal session
    async with get_multi_db_session("portal") as portal_session:
        result = await portal_session.execute(select(User).limit(5))
        portal_users = result.scalars().all()
    
    return {
        "website_user_count": len(website_users),
        "portal_user_count": len(portal_users)
    }


# ============================================================================
# EXAMPLE 6: Transaction management across databases
# ============================================================================
@router.post("/sync-organization/{org_id}")
async def sync_organization(
    org_id: int,
    website_db: WebsiteDB,
    portal_db: PortalDB
):
    """
    Demonstrates proper error handling when working with multiple databases.
    Each database has its own transaction context.
    """
    from common.sqlalchemy_models.organization_model import Organization
    
    try:
        # Get organization from website
        result = await website_db.execute(
            select(Organization).where(Organization.id == org_id)
        )
        website_org = result.scalar_one_or_none()
        
        if not website_org:
            raise HTTPException(status_code=404, detail="Organization not found")
        
        # Sync to portal
        result = await portal_db.execute(
            select(Organization).where(Organization.id == org_id)
        )
        portal_org = result.scalar_one_or_none()
        
        if portal_org:
            portal_org.name = website_org.name
            portal_org.email = website_org.email
        else:
            portal_org = Organization(
                id=website_org.id,
                name=website_org.name,
                email=website_org.email
            )
            portal_db.add(portal_org)
        
        # Commit portal changes
        await portal_db.commit()
        
        return {"status": "success", "org_id": org_id}
        
    except HTTPException:
        raise
    except Exception as e:
        # Portal transaction will be rolled back automatically
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")


# ============================================================================
# EXAMPLE 7: Raw SQL queries with both databases
# ============================================================================
@router.get("/database-stats")
async def get_database_stats(
    website_db: WebsiteDB,
    portal_db: PortalDB
):
    """
    Execute raw SQL queries on both databases.
    """
    # Get website stats
    website_result = await website_db.execute(text("""
        SELECT 
            (SELECT COUNT(*) FROM users.users) as user_count,
            (SELECT COUNT(*) FROM users.organizations) as org_count
    """))
    website_stats = website_result.one()
    
    # Get portal stats
    portal_result = await portal_db.execute(text("""
        SELECT 
            (SELECT COUNT(*) FROM users.users) as user_count,
            (SELECT COUNT(*) FROM users.organizations) as org_count
    """))
    portal_stats = portal_result.one()
    
    return {
        "website": {
            "users": website_stats.user_count,
            "organizations": website_stats.org_count
        },
        "portal": {
            "users": portal_stats.user_count,
            "organizations": portal_stats.org_count
        }
    }


# ============================================================================
# WEBSOCKET EXAMPLES - SAME PATTERN AS REST API
# ============================================================================
"""
WebSocket handlers use the EXACT SAME pattern as REST API routes:
1. Get db_m (website) and db_t (portal) sessions in the route handler
2. Pass them to your handler function
3. Handler accepts db_m and db_t parameters (same as REST API)

This keeps REST API and WebSocket consistent - when you change one, you change both!
"""

# ============================================================================
# EXAMPLE 8: WebSocket with both databases (like REST API)
# ============================================================================

# In your websocket_routes.py file:
"""
from common.db.multi_db_session import get_multi_db_session

async def handle_websocket_action(
    message: dict,
    connection_id: str,
    user_id: int,
    org_id: Optional[int]
):
    '''
    Route handler gets DB sessions and passes to handler function.
    EXACT SAME PATTERN as REST API routes with db_m and db_t.
    '''
    try:
        # Get database sessions (like REST API pattern with db_m and db_t)
        async with get_multi_db_session("website") as db_m:
            async with get_multi_db_session("portal") as db_t:
                # Parse and validate client message into Pydantic form
                form = MyActionForm(**message)
                
                # Call handler with DB sessions (REST API pattern)
                await my_action_handler(form, db_m, db_t, connection_id, user_id, org_id)
    
    except ValidationError as e:
        await websocket_manager.send_message(
            connection_id,
            Message(type='error', message=f'Invalid request: {str(e)}')
        )
    except Exception as e:
        await websocket_manager.send_message(
            connection_id,
            Message(type='error', message=f'Operation failed: {str(e)}')
        )
"""

# In your handler file (e.g., handler_my_action.py):
"""
from pydantic import BaseModel
from common.utils.utils_websocket import websocket_manager, Message

class MyActionForm(BaseModel):
    action: str
    data_id: int

async def my_action_handler(
    form: MyActionForm,
    db_m,  # Website database (WebsiteDB) - like REST API pattern
    db_t,  # Portal database (PortalDB) - like REST API pattern
    connection_id: str,
    user_id: int,
    org_id: Optional[int]
):
    '''
    Handler accepts db_m and db_t just like REST API routes!
    Uses only what it needs (usually just db_t for my_trials data).
    '''
    
    # Use db_t (portal) for my_trials/workflow/chat data
    from sqlalchemy import select
    from common.sqlalchemy_models.my_trials.trial import Trial
    
    result = await db_t.execute(
        select(Trial).where(Trial.id == form.data_id)
    )
    trial = result.scalar_one_or_none()
    
    if not trial:
        await websocket_manager.send_message(
            connection_id,
            Message(type='error', message='Trial not found')
        )
        return
    
    # If you needed user data, you'd use db_m (website)
    # from common.sqlalchemy_models.auth.user import User
    # user_result = await db_m.execute(select(User).where(User.id == user_id))
    
    await websocket_manager.send_message(
        connection_id,
        Message(type='data', message=json.dumps({'trial_name': trial.name}))
    )
"""

# ============================================================================
# EXAMPLE 9: Real WebSocket handler pattern (from your codebase)
# ============================================================================

# This is how your chat handler works (handler_chat_websocket.py):
"""
async def handler(
    form: SendChatMessageForm,
    db_m,  # Website database (WebsiteDB) - like REST API pattern
    db_t,  # Portal database (PortalDB) - like REST API pattern
    connection_id: str,
    user_id: int,
    org_id: Optional[int]
):
    '''
    Chat handler uses the SAME pattern as workflow REST API routes.
    Accepts db_m and db_t, but only uses db_t (where chat data lives).
    '''
    
    # Use db_t (portal) for chat operations
    from sqlalchemy import update
    from common.sqlalchemy_models.my_trials._agent.chat import Conversation
    
    # Set conversation status
    result = await db_t.execute(
        update(Conversation)
        .where(Conversation.id == form.conversation_id)
        .values(status='in_progress')
    )
    await db_t.commit()
    
    # ... streaming logic ...
    
    # Reset conversation status
    await db_t.execute(
        update(Conversation)
        .where(Conversation.id == form.conversation_id)
        .values(status='active')
    )
    await db_t.commit()
"""

# ============================================================================
# KEY TAKEAWAYS
# ============================================================================
"""
✅ REST API and WebSocket use the SAME pattern:
   - db_m (WebsiteDB) for website database
   - db_t (PortalDB) for portal database

✅ Database assignment (SAME for both REST API and WebSocket):
   - db_m (website): Users, organizations, permissions
   - db_t (portal): my_trials, workflow, chat, site_selection, agents

✅ Pattern consistency:
   REST API:  handler(form, db_t) or handler(form, db_m, db_t)
   WebSocket: handler(form, db_m, db_t, connection_id, user_id, org_id)
   
   Same db_m and db_t parameters - just with extra WebSocket context!

✅ When you change REST API, you change WebSocket the same way:
   - Same database connections
   - Same nomenclature  
   - Same transaction handling
   
✅ Import paths:
   REST API:  from common.db.multi_db_dependencies import WebsiteDB, PortalDB
   WebSocket: from common.db.multi_db_session import get_multi_db_session
   
   But both use the same underlying get_multi_db_session() function!

✅ WebSocket Architecture:
   - ConnectionManager (utils_websocket.py) manages WebSocket connections
   - WebSocketPubSubManager (cache/redis_pubsub.py) handles Redis Pub/Sub
   - Clean separation: Connection lifecycle vs Redis coordination
   - All Redis utilities centralized in cache/ folder
"""
