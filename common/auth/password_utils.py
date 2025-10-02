"""
Password hashing and verification utilities using bcrypt.

This module provides a centralized way to hash and verify passwords
using bcrypt, ensuring consistency across the application.
"""

import bcrypt
from typing import Union


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.
    
    Args:
        password: Plain text password to hash
        
    Returns:
        Hashed password as a UTF-8 string
        
    Note:
        Bcrypt has a maximum password length of 72 bytes.
        For passwords longer than 72 bytes, consider using
        a preprocessing step (e.g., SHA-256 hashing first).
    """
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: Union[str, bytes]) -> bool:
    """
    Verify a password against a bcrypt hash.
    
    Args:
        plain_password: Plain text password to verify
        hashed_password: Hashed password (as string or bytes)
        
    Returns:
        True if password matches, False otherwise
    """
    password_bytes = plain_password.encode('utf-8')
    
    # Ensure hashed_password is bytes
    if isinstance(hashed_password, str):
        hash_bytes = hashed_password.encode('utf-8')
    else:
        hash_bytes = hashed_password
    
    try:
        return bcrypt.checkpw(password_bytes, hash_bytes)
    except Exception:
        return False
