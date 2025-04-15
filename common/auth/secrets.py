import json
import os
from typing import Dict, Optional, Tuple
import boto3
from botocore.exceptions import ClientError
import logging
from datetime import datetime, timedelta, timezone

# Configure logging
logger = logging.getLogger(__name__)

# Cache for database credentials and JWT keys
_db_secrets_cache = {}
_jwt_keys_cache = {}
_cache_expiry = {}

# Cache expiration time (4 hours)
CACHE_TTL_SECONDS = 14400

def get_jwt_keys(project_name: str, stage: str) -> Dict[str, str]:
    """
    Get JWT keys from AWS Secrets Manager with caching.
    
    Returns a dictionary with 'key' and 'previous_key'
    """
    secret_name = f"{project_name}/{stage}/jwt/auth/key"
    cache_key = f"jwt_{secret_name}"
    
    # Check if we have a cached value that hasn't expired
    current_time = datetime.now(timezone.utc)
    if (cache_key in _jwt_keys_cache and 
            cache_key in _cache_expiry and 
            current_time < _cache_expiry[cache_key]):
        logger.info(f"Using cached JWT keys for {secret_name}")
        return _jwt_keys_cache[cache_key]

    # Default values in case secrets manager is not accessible
    default_keys = {
        "key": os.environ.get("JWT_SECRET_KEY", "LOCAL_JWT_SECRET_KEY"),
        "previous_key": os.environ.get("JWT_PREVIOUS_SECRET_KEY", "")
    }
    
    # Only use environment variables if explicitly told not to fetch from AWS
    if os.environ.get("USE_LOCAL_SECRETS") == "true":
        logger.info(f"Using local environment variables for JWT keys")
        return default_keys
    
    try:

        # Create a Secrets Manager client
        logger.info(f"Fetching JWT keys from AWS Secrets Manager: {secret_name}")
        session = boto3.session.Session()
        client = session.client(service_name='secretsmanager')
        
        # Get the secret value
        response = client.get_secret_value(SecretId=secret_name)
        if 'SecretString' in response:
            secret_value = response['SecretString']
            jwt_keys = json.loads(secret_value)
            
            # Validate the structure
            if not isinstance(jwt_keys, dict) or 'key' not in jwt_keys:
                logger.warning(f"Invalid JWT key format in secret {secret_name}, using defaults")
                jwt_keys = default_keys
        else:
            logger.warning(f"No string value in secret {secret_name}, using defaults")
            jwt_keys = default_keys
            
        # Cache the result with expiration
        _jwt_keys_cache[cache_key] = jwt_keys
        _cache_expiry[cache_key] = current_time + timedelta(seconds=CACHE_TTL_SECONDS)
        
        return jwt_keys
        
    except ClientError as e:
        logger.error(f"Error retrieving JWT keys from AWS Secrets Manager: {e}")
        return default_keys