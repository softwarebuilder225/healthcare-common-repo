# Import all EHR-related models to ensure they're registered with SQLAlchemy
from .fhir import *
from .patschema import *

__all__ = []
