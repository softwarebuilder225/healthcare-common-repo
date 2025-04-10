# app/db/dependencies.py
from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from common.db.session import get_async_db

# Type alias for database dependency
DBSession = Annotated[AsyncSession, Depends(get_async_db)]