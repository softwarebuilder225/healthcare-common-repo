import logging
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration

logger = logging.getLogger(__name__)

def initialize_fastapi_backend_sentry(env="development", traces_sample_rate=1.0):
    """
    Initialize Sentry SDK with the appropriate configuration.
    
    Args:
        env (str): Environment name (development, staging, production)
        traces_sample_rate (float): Percentage of transactions to capture (0.0 to 1.0)
    
    Returns:
        None
    """
    try:
        logger.info(f"Initializing Sentry in {env} environment")
        
        sentry_sdk.init(
            dsn="https://eeea06507662f4ed44d093f79adb4301@o4507149644464128.ingest.us.sentry.io/4509275547500544",
            send_default_pii=True,
            integrations=[
                FastApiIntegration(),
            ],
            # Set traces_sample_rate for performance monitoring
            traces_sample_rate=traces_sample_rate,
            # Set environment tag
            environment=env,
        )
        
        logger.info("Sentry initialization complete")
    except Exception as e:
        logger.error(f"Failed to initialize Sentry: {e}", exc_info=True)
        # Don't raise - allow the app to start even if Sentry initialization fails



def initialize_fastapi_agentic_platform_sentry(env="development", traces_sample_rate=1.0):
    """
    Initialize Sentry SDK with the appropriate configuration.
    
    Args:
        env (str): Environment name (development, staging, production)
        traces_sample_rate (float): Percentage of transactions to capture (0.0 to 1.0)
    
    Returns:
        None
    """
    try:
        logger.info(f"Initializing Sentry in {env} environment")
        
        sentry_sdk.init(
            dsn="https://d78073476e47a219bfe9fc54217f219d@o4507149644464128.ingest.us.sentry.io/4510000436609024",
            send_default_pii=True,
            integrations=[
                FastApiIntegration(),
            ],
            # Set traces_sample_rate for performance monitoring
            traces_sample_rate=traces_sample_rate,
            # Set environment tag
            environment=env,
        )
        
        logger.info("Sentry initialization complete")
    except Exception as e:
        logger.error(f"Failed to initialize Sentry: {e}", exc_info=True)
        # Don't raise - allow the app to start even if Sentry initialization fails