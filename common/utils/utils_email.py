def normalize_email(email: str) -> str:
    """
    Normalize email address by converting to lowercase
    
    Args:
        email: Email address to normalize
        
    Returns:
        Normalized email address
    """
    if not email:
        return ""
    return email.strip().lower()