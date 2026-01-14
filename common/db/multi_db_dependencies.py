# common/db/multi_db_dependencies.py
"""
Multi-database dependency injection for FastAPI routes.

This module provides convenient dependency functions for injecting
database sessions from different databases into FastAPI routes.

Example usage in routes:
    from common.db.multi_db_dependencies import WebsiteDB, PortalDB
    
    @router.get("/website-users")
    async def get_website_users(db: WebsiteDB):
        # db is connected to website database
        result = await db.execute(select(User))
        return result.scalars().all()
    
    @router.get("/portal-users")
    async def get_portal_users(db: PortalDB):
        # db is connected to portal database
        result = await db.execute(select(User))
        return result.scalars().all()
    
    @router.post("/sync-user")
    async def sync_user(
        website_db: WebsiteDB,
        portal_db: PortalDB
    ):
        # Access both databases in same route
        user = await website_db.execute(select(User).where(User.id == 1))
        # ... sync to portal_db
"""

from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from common.db.multi_db_session import get_multi_db


# Dependency functions for each database type
async def get_website_db():
    """Dependency to get website database session"""
    async for session in get_multi_db("website"):
        yield session


async def get_portal_db():
    """Dependency to get portal database session"""
    async for session in get_multi_db("portal"):
        yield session


# Type aliases for cleaner route signatures
WebsiteDB = Annotated[AsyncSession, Depends(get_website_db)]
PortalDB = Annotated[AsyncSession, Depends(get_portal_db)]

# For backward compatibility, keep the default DB pointing to website
# This allows existing code to work without changes
async def get_default_db():
    """Default database (website) for backward compatibility"""
    async for session in get_multi_db("website"):
        yield session


DBSession = Annotated[AsyncSession, Depends(get_default_db)]
