from pydantic import BaseModel, EmailStr
from typing import Optional

class UserCreate(BaseModel):
    """Base model for user creation requests"""
    email: EmailStr
    password: str
    name: Optional[str] = None

class PreRegisterRequest(UserCreate):
    """Request model for pre-registration"""
    pass

class EmailVerificationRequest(BaseModel):
    """Request model for email verification"""
    email: EmailStr
    token: str