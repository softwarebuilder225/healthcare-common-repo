# app/db/base_class.py
from __future__ import annotations
from typing import Any, Dict, TypeVar
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, DateTime, inspect, BigInteger
from sqlalchemy.sql import func

# THIS THE NEW BASE CLASS 

class CustomBase:
    """Custom base class for all SQLAlchemy models"""
        
    # Add created_at and updated_at to all models by default with timezone support
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)
    updated_by = Column(BigInteger, nullable=True)

    # Helper method to convert model instance to dictionary
    def to_dict(self) -> Dict[str, Any]:
        return {c.key: getattr(self, c.key)
                for c in inspect(self).mapper.column_attrs}
    

# Create the Base class
Base = declarative_base(cls=CustomBase)

# Define a generic type for models
ModelType = TypeVar("ModelType", bound=Base)

# Example usage in a model class:
"""
from common.base_class import Base

class User(Base):
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True)
    
    # No need to define created_at and updated_at - they're already in the Base class
"""