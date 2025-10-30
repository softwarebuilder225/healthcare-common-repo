# app/db/base_class.py
from __future__ import annotations
from typing import Any, Dict, TypeVar
from datetime import datetime, timezone
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, DateTime, inspect, BigInteger
from sqlalchemy.sql import func


class CustomBase:
    """Custom base class for all SQLAlchemy models"""
        
    # Add created_at and updated_at to all models by default with timezone support
    # Use Python datetime for created_at to ensure unique timestamps when creating multiple objects
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=func.now(), nullable=False)
    updated_by = Column(BigInteger, nullable=True)

    # Helper method to convert model instance to dictionary
    def to_dict(self) -> Dict[str, Any]:
        return {c.key: getattr(self, c.key)
                for c in inspect(self).mapper.column_attrs}
    

# Create the Base class
Base = declarative_base(cls=CustomBase)

# Define a generic type for models
ModelType = TypeVar("ModelType", bound=Base)