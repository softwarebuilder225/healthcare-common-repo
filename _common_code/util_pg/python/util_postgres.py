import os
import inspect
import traceback
import boto3
import botocore
import urllib3
import json 
import asyncio
import logging
from typing                     import Any, Dict, Optional, TypeVar, Callable
from contextlib                 import contextmanager, asynccontextmanager

from sqlalchemy                 import create_engine, text
from sqlalchemy.orm             import sessionmaker
from sqlalchemy.ext.asyncio     import create_async_engine, AsyncSession
from sqlalchemy.future          import select
from sqlalchemy_models.users    import User, UserActiveConnection
from datetime                   import datetime

# Set up logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=(logging.DEBUG if os.getenv('DEBUG') == 'True' else logging.INFO))

# Type variables
T = TypeVar('T', bound=Callable)

class GlobalCache:
    ssm_parameters          : Dict[str, str] = {}
    secrets                 : Dict[str, Dict[str, Any]] = {}
    secret_cache            : Optional[Any] = None
    boto3_clients           : Dict[str, Any] = {}    
    sqlalchemy_engine       : Optional[Any] = None
    async_engine            : Optional[Any] = None
    session_factory         : Optional[Any] = None
    async_session_factory   : Optional[Any] = None
    env_vars                : Dict[str, Any] = {}
    
    DB_POOL_CONFIG = {
        'pool_size'     : 5,
        'max_overflow'  : 2,
        'pool_timeout'  : 5,
        'pool_recycle'  : 1800,
        'pool_pre_ping' : True,
        'pool_use_lifo': True    
    }
    
    LOCAL_DB_POOL_CONFIG = {
        'pool_size'     : 100,
        'max_overflow'  : 500,
        'pool_timeout'  : 60,
        'pool_recycle'  : 300,  # 5 minutes for local
        'pool_pre_ping' : True
    }

class Event:
    def __init__(self, e: Dict[str, Any]):
        self.__dict__.update(e)

# HTTP client for AWS Parameters and Secrets Lambda Extension
http = urllib3.PoolManager()
port = os.getenv('PARAMETERS_SECRETS_EXTENSION_HTTP_PORT', '2773')

@contextmanager
def get_db_session():
    """Context manager for database sessions"""
    session = get_session()
    try:
        yield session
    finally:
        session.close()

@asynccontextmanager
async def get_async_db_session():
    """Context manager for async database sessions"""
    session = get_session(is_async=True)
    try:
        yield session
    finally:
        await session.close()

def validate_connection(engine) -> bool:
    """Validate database connection - only used during initial engine creation"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            return True
    except Exception as e:
        logger.error(f"Database connection validation failed: {str(e)}")
        return False

def get_environment_variables() -> Dict[str, Any]:
    """Get cached environment variables"""
    if not GlobalCache.env_vars:
        GlobalCache.env_vars = {
            'env_region'                : os.getenv("ENV_REGION", "us-east-1"),
            'env_sns_topic_error_arn'   : os.getenv("ENV_SNS_TOPIC_ERROR_ARN"),
            'env_sns_topic_success_arn' : os.getenv("ENV_SNS_TOPIC_SUCCESS_ARN"),
            'project_name'              : os.getenv("PROJECT_NAME", "kitsa"),
            'stage'                     : os.getenv("STAGE", "dev"),
            'cognito_user_pool_id'      : os.getenv("COGNITO_USER_POOL_ID", 'us-east-1_WxcNHMbRm'),
        }
    return GlobalCache.env_vars

def get_parameter_value(parameter_name: str) -> str:
    if parameter_name in GlobalCache.ssm_parameters:
        return GlobalCache.ssm_parameters[parameter_name]
        
    try:
        if os.getenv('AWS_SESSION_TOKEN'):
            extension_url = f'/systemsmanager/parameters/get/?name={parameter_name}'
            response = retrieve_extension_value(extension_url)
            value = response.get('Parameter', {}).get('Value')
            if value:
                GlobalCache.ssm_parameters[parameter_name] = value
                return value
    except Exception:
        pass
        
    return get_cached_parameter(parameter_name)

def get_secret_value(secret_arn: str) -> Dict[str, Any]:
    """Get secret with fallback strategy"""
    try:
        # Try Lambda Extension first
        if os.getenv('AWS_SESSION_TOKEN'):  # Check if running in Lambda
            extension_url = f'/secretsmanager/get?secretId={secret_arn}'
            response = retrieve_extension_value(extension_url)
            return json.loads(response['SecretString'])
    except Exception as e:
        logger.warning(f"Failed to get secret from Extension: {str(e)}")

    # Fallback to direct API call with caching
    return get_cached_secret(secret_arn)


def get_boto3_client(service_name: str, region: Optional[str] = None) -> Any:
    key = f"{service_name}_{region or 'default'}"
    return GlobalCache.boto3_clients.get(key) or _create_boto3_client(service_name, region)

def _create_boto3_client(service_name: str, region: Optional[str] = None) -> Any:
    if region is None:
        region = get_environment_variables()['env_region']
    key = f"{service_name}_{region}"
    config = botocore.config.Config(
        connect_timeout=1,
        read_timeout=1,
        retries={'max_attempts': 2},
        tcp_keepalive=True
    )
    client = boto3.client(service_name, region_name=region, config=config)
    GlobalCache.boto3_clients[key] = client
    return client

def get_cached_parameter(parameter_name: str, ssm_client: Optional[Any] = None) -> str:
    """Get parameter from cache or SSM"""
    if parameter_name not in GlobalCache.ssm_parameters:
        if ssm_client is None:
            ssm_client = get_boto3_client('ssm')
        response = ssm_client.get_parameter(Name=parameter_name)
        GlobalCache.ssm_parameters[parameter_name] = response['Parameter']['Value']
    return GlobalCache.ssm_parameters[parameter_name]

def get_cached_secret(secret_arn: str, secrets_client: Optional[Any] = None) -> Dict[str, Any]:
    """Get secret from cache or Secrets Manager"""
    if secret_arn not in GlobalCache.secrets:
        if secrets_client is None:
            secrets_client = get_boto3_client('secretsmanager')
        secret = secrets_client.get_secret_value(SecretId=secret_arn)
        GlobalCache.secrets[secret_arn] = json.loads(secret['SecretString'])
    return GlobalCache.secrets[secret_arn]


def get_or_create_engine(username: str, password: str, endpoint_url: str, database: str, is_async: bool = False, is_local: bool = False) -> Any:
    """Get or create SQLAlchemy engine with connection pooling"""
    # Choose appropriate pool config
    pool_config = GlobalCache.LOCAL_DB_POOL_CONFIG if is_local else GlobalCache.DB_POOL_CONFIG

    if is_async:
        if GlobalCache.async_engine is None:
            GlobalCache.async_engine = create_async_engine(
                f"postgresql+asyncpg://{username}:{password}@{endpoint_url}:5432/{database}",
                **pool_config,
                echo=False,
                future=True 
            )
        return GlobalCache.async_engine
    else:
        if GlobalCache.sqlalchemy_engine is None:
            GlobalCache.sqlalchemy_engine = create_engine(
                f"postgresql://{username}:{password}@{endpoint_url}:5432/{database}",
                **pool_config
            )
        return GlobalCache.sqlalchemy_engine

def get_session(is_async: bool = False) -> Any:
    """Get SQLAlchemy session"""
    if is_async:
        if GlobalCache.async_session_factory is None:
            GlobalCache.async_session_factory = sessionmaker(
                bind                =   GlobalCache.async_engine,
                class_              =   AsyncSession,
                expire_on_commit    =   False
            )
        return GlobalCache.async_session_factory()
    else:
        if GlobalCache.session_factory is None:
            GlobalCache.session_factory = sessionmaker(bind=GlobalCache.sqlalchemy_engine)
        return GlobalCache.session_factory()

def retrieve_extension_value(url: str) -> Dict[str, Any]: 
    """Retrieve value from AWS Parameters and Secrets Lambda Extension"""
    try:
        url         = f'http://localhost:{port}{url}'
        headers     = {"X-Aws-Parameters-Secrets-Token": os.environ.get('AWS_SESSION_TOKEN')}
        response    = http.request("GET", url, headers=headers)
        return json.loads(response.data)
    except Exception as e:
        logger.error(f"Failed to retrieve extension value: {str(e)}")
        raise

def create_connection_response(user: Optional[Any], user_active_connection: Optional[Any]) -> Dict[str, Any]:
    """Create standardized connection response"""
    now = datetime.now(tz=None)
    last_updated_info = {
        "last_updated_user_id"      : user.user_id if user else None,
        'last_updated_display_date' : now.strftime("%d %b %Y %H:%M:%S"),
        'last_updated_timestamp'    : now.timestamp(),
    }

    base_response = {
        'user_details'      : user.as_dict() if user else {},
        'active_org_id'     : None,
        'active_org_name'   : None,
        'active_org_type'   : None,
        'active_group_id'   : None,
        'active_group_name' : None,
        'active_group_type' : None,
        'user_name'         : None,
        'last_updated_info' : last_updated_info
    }

    if user is None or user_active_connection is None:
        return base_response

    last_updated_info["last_updated_user_name"] = user_active_connection.active_display_name

    return {
        'user_details'      : user.as_dict(),
        'active_org_id'     : user_active_connection.active_org_id,
        'active_org_name'   : user_active_connection.active_org_name,
        'active_org_type'   : user_active_connection.active_org_type,
        'active_group_id'   : user_active_connection.active_group_id,
        'active_group_name' : user_active_connection.active_group_name,
        'active_group_type' : user_active_connection.active_group_type,
        'user_name'         : user_active_connection.active_display_name,
        'last_updated_info' : last_updated_info
    }

def find_active_connection(user_id: str) -> Dict[str, Any]:
    """Find active connection with connection pooling"""
    with get_db_session() as session:
        user = session.query(User).filter_by(user_id=user_id).first()
        user_active_connection = session.query(UserActiveConnection).filter_by(user_id=user_id).first()
        return create_connection_response(user, user_active_connection)

async def async_find_active_connection(user_id: str, session: Optional[AsyncSession] = None) -> Dict[str, Any]:
    """Find active connection asynchronously"""
    if session is None:
        async with get_async_db_session() as session:
            return await _do_find_active_connection(user_id, session)
    else:
        return await _do_find_active_connection(user_id, session)

async def _do_find_active_connection(user_id: str, session: AsyncSession) -> Dict[str, Any]:
    """Internal function to perform the actual database queries"""
    try:
        # Execute queries sequentially instead of concurrently
        user_query = select(User).filter_by(user_id=user_id)
        user_result = await session.execute(user_query)
        user = user_result.scalars().first()

        connection_query = select(UserActiveConnection).filter_by(user_id=user_id)
        connection_result = await session.execute(connection_query)
        user_active_connection = connection_result.scalars().first()
        
        return create_connection_response(user, user_active_connection)
    except Exception as e:
        logger.error(f"Error in _do_find_active_connection: {str(e)}")
        raise

def handle_local_connection_sync(
    event: Dict[str, Any],
    context: Any,
    func: Callable,
    project_name: str,
    stage: str,
    user_id: str,
    event_body: Dict[str, Any]
) -> Any:
    """Handle local development database connections with SSH tunnel for synchronous operations"""
    server = None
    engine = None
    session = None

    try:
        # Import SSH tunnel
        from sshtunnel import SSHTunnelForwarder

        # Get credentials and parameters
        secret_manager_arn = get_cached_parameter(
            f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_secret_arn'
        )
        secret = get_cached_secret(secret_manager_arn)
        
        dir_path = os.path.dirname(os.path.realpath(__file__))
        ssh_key_path = f"{dir_path}/{get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_pem_file')}.pem"
        ssh_host = get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name')
        ssh_username = get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username')
        rds_pg_proxy_endpoint = get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_db_proxy_endpoint')

        # Establish SSH tunnel
        server = SSHTunnelForwarder(
            (ssh_host, 22),
            ssh_username=ssh_username,
            ssh_pkey=ssh_key_path,
            remote_bind_address=(rds_pg_proxy_endpoint, 5432)
        )
        server.start()

        # Clean up existing engine
        if GlobalCache.sqlalchemy_engine is not None:
            GlobalCache.sqlalchemy_engine.dispose()
            GlobalCache.sqlalchemy_engine = None
            GlobalCache.session_factory = None

        # Create new engine
        connection_url = (
            f"postgresql://{secret['username']}:{secret['password']}"
            f"@localhost:{server.local_bind_port}/{secret['dbname']}"
        )
        engine = create_engine(
            connection_url,
            **GlobalCache.LOCAL_DB_POOL_CONFIG
        )
        GlobalCache.sqlalchemy_engine = engine

        # Create session
        session = get_session(is_async=False)

        # Prepare event object
        e = {
            **get_environment_variables(),
            'event_body': event_body,
            'user_id': user_id,
        }

        # Get user connection info
        connection_info = find_active_connection(user_id)
        e.update(connection_info)
        event_object = Event(e)

        # Execute handler
        return func(event, context, event_object, session)

    except Exception as e:
        logger.error(f"Error in handle_local_connection_sync: {str(e)}")
        return publish_error_message(str(e))

    finally:
        if session:
            session.close()
        if engine:
            engine.dispose()
        if server and server.is_active:
            server.stop()


def process_event_rds(*args):
    required_params = set(args)

    def decorator(func: T) -> T:
        def wrapper(event: Dict[str, Any], context: Any):
            session = None
            try:
                # Validate event
                user_id = event.get('context', {}).get('sub')
                if not user_id:
                    return publish_error_message('user_id not passed as context in the query header')

                event_body = event.get('body', {})
                missing_params = required_params - set(event_body.keys())
                if missing_params:
                    return publish_error_message(f"Missing parameters: {missing_params}")
                
                # Get environment variables
                env_vars = get_environment_variables()
                project_name = env_vars['project_name']
                stage = env_vars['stage']

                # Handle local development
                if event_body.get('_rds_conn_') == 'local':
                    return handle_local_connection_sync(
                    event, context, func,
                    project_name, stage,
                    user_id, event_body
                )

                try:
                    # Get RDS credentials and endpoint using Lambda extension
                    secret_manager_arn = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_secret_arn')
                    secret = get_secret_value(secret_manager_arn)
                    rds_pg_proxy_endpoint = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_db_proxy_endpoint')

                except Exception as e:
                    logger.error(f"Failed to retrieve database credentials: {str(e)}")
                    raise

                # Get or create database connection
                pg_conn = get_or_create_engine(
                    secret['username'],
                    secret['password'],
                    rds_pg_proxy_endpoint,
                    secret['dbname']
                )

                # Create event object
                e = {
                    **env_vars,
                    'event_body': event_body,
                    'user_id': user_id,
                }

                # Get user connection info
                e.update(find_active_connection(user_id))
                event_object = Event(e)

                return func(event, context, event_object, pg_conn)

            except Exception as e:
                logger.error(f"Error in process_event_rds: {str(e)}")
                return publish_error_message(e)
            finally:
                if session:
                    session.close()
        return wrapper
    return decorator

async def handle_local_connection_async(
    event: Dict[str, Any],
    context: Any,
    func: Callable,
    project_name: str,
    stage: str,
    user_id: str,
    event_body: Dict[str, Any]
) -> Any:
    """
    Handle local development database connections with SSH tunnel
    Args:
        event: Lambda event
        context: Lambda context
        func: Handler function to execute
        project_name: Project name for parameter lookup
        stage: Environment stage
        user_id: User ID for connection
        event_body: Request body
    Returns:
        Handler function response
    """
    server = None
    engine = None
    async_session = None

    try:
        # Import SSH tunnel
        try:
            from sshtunnel import SSHTunnelForwarder
        except ImportError:
            return publish_error_message("SSH tunnel package not available in local environment")

        # Get database credentials and SSH parameters
        try:
            # Get RDS credentials
            secret_manager_arn = get_cached_parameter(
                f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_secret_arn'
            )
            secret = get_cached_secret(secret_manager_arn)
            
            # Get SSH tunnel parameters
            dir_path = os.path.dirname(os.path.realpath(__file__))
            ssh_key_path = f"{dir_path}/{get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_pem_file')}.pem"
            ssh_host = get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name')
            ssh_username = get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username')
            rds_pg_proxy_endpoint = get_cached_parameter(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_db_proxy_endpoint')

        except Exception as e:
            logger.error(f"Failed to retrieve configuration parameters: {str(e)}")
            return publish_error_message("Failed to retrieve database configuration parameters")

        # Establish SSH tunnel
        try:
            server = SSHTunnelForwarder(
                (ssh_host, 22),
                ssh_username=ssh_username,
                ssh_pkey=ssh_key_path,
                remote_bind_address=(rds_pg_proxy_endpoint, 5432)
            )
            server.start()
            logger.info("SSH Tunnel Established Successfully")

        except Exception as e:
            logger.error(f"Failed to establish SSH tunnel: {str(e)}")
            return publish_error_message("Failed to establish SSH tunnel connection")

        # Set up database connection
        try:
            # Clean up existing engine if present
            if GlobalCache.async_engine is not None:
                try:
                    await GlobalCache.async_engine.dispose()
                except Exception as e:
                    logger.warning(f"Error disposing existing engine: {str(e)}")
                finally:
                    GlobalCache.async_engine = None
                    GlobalCache.async_session_factory = None

            # Create new database engine
            connection_url = (
                f"postgresql+asyncpg://{secret['username']}:{secret['password']}"
                f"@localhost:{server.local_bind_port}/{secret['dbname']}"
            )
            engine = create_async_engine(
                connection_url,
                **GlobalCache.LOCAL_DB_POOL_CONFIG
            )
            GlobalCache.async_engine = engine

            # Validate database connection
            try:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                logger.info("Database Connection Validated Successfully")
            except Exception as e:
                raise Exception(f"Database connection validation failed: {str(e)}")

            # Create database session
            async_session = get_session(is_async=True)

            # Prepare event object with environment and user info
            e = {
                **get_environment_variables(),
                'event_body': event_body,
                'user_id': user_id,
            }

            # Get user connection information
            try:
                connection_info = await _do_find_active_connection(user_id, async_session)
                e.update(connection_info)
                event_object = Event(e)
            except Exception as e:
                raise Exception(f"Failed to retrieve user connection information: {str(e)}")

            # Execute the handler function
            try:
                return await func(event, context, event_object, async_session)
            except Exception as e:
                raise Exception(f"Handler function execution failed: {str(e)}")

        except Exception as e:
            logger.error(f"Database operation error: {str(e)}")
            return publish_error_message(f"Database operation failed: {str(e)}")

    except Exception as e:
        logger.error(f"Unexpected error in handle_local_connection: {str(e)}")
        return publish_error_message(f"Unexpected error: {str(e)}")

    finally:
        # Clean up resources
        try:
            # Close database session
            if async_session:
                try:
                    await async_session.close()
                    logger.info("Database Session Closed Successfully")
                except Exception as e:
                    logger.warning(f"Error closing database session: {str(e)}")

            # Dispose database engine
            if engine:
                try:
                    await engine.dispose()
                    logger.info("Database Engine Disposed Successfully")
                except Exception as e:
                    logger.warning(f"Error disposing database engine: {str(e)}")

            # Stop SSH tunnel
            if server and server.is_active:
                try:
                    server.stop()
                    logger.info("SSH Tunnel Closed Successfully")
                except Exception as e:
                    logger.warning(f"Error closing SSH tunnel: {str(e)}")

        except Exception as e:
            logger.error(f"Error in resource cleanup: {str(e)}")



def async_process_event_rds(*args):
    """Decorator for async RDS-connected Lambda functions"""
    def decorator(func: T) -> T:
        async def wrapper(event: Dict[str, Any], context: Any):
            async_session = None
            try:
                # Validate event
                user_id = event.get('context', {}).get('sub')
                if not user_id:
                    return publish_error_message('user_id not passed as context in the query header')

                event_body = event.get('body', {})
                if not isinstance(event_body, dict):
                    return publish_error_message('Invalid event body format')

                for param in args:
                    if event_body.get(param) is None:
                        return publish_error_message(f"Mandatory Parameter: {param} is required")

                # Get environment variables
                env_vars = get_environment_variables()
                project_name = env_vars['project_name']
                stage = env_vars['stage']

                # Handle local development
                if event_body.get('_rds_conn_') == 'local':
                    return await handle_local_connection_async(
                        event, context, func,
                        project_name, stage,
                        user_id, event_body
                    )

                try:
                    # Get RDS credentials and endpoint
                    secret_manager_arn = get_parameter_value(
                        f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_secret_arn'
                    )
                    secret = get_secret_value(secret_manager_arn)
                    rds_pg_proxy_endpoint = get_parameter_value(
                        f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_db_proxy_endpoint'
                    )

                    # Get or create async database engine
                    get_or_create_engine(
                        secret['username'],
                        secret['password'],
                        rds_pg_proxy_endpoint,
                        secret['dbname'],
                        is_async=True
                    )

                except Exception as e:
                    logger.error(f"Failed to retrieve database credentials: {str(e)}")
                    raise

                # Create async session
                async_session = get_session(is_async=True)

                # Create event object
                e = {
                    **env_vars,
                    'event_body': event_body,
                    'user_id': user_id,
                }

                # Get user connection info
                e.update(await async_find_active_connection(user_id, async_session))
                event_object = Event(e)

                # Execute the handler with the session
                return await func(event, context, event_object, async_session)

            except Exception as e:
                logger.error(f"Error in async_process_event_rds: {str(e)}")
                return publish_error_message(e)
            finally:
                if async_session:
                    await async_session.close()
        return wrapper
    return decorator

def process_event(*args):
    """Decorator for non-RDS Lambda functions"""
    def decorator(func: T) -> T:
        def wrapper(event: Dict[str, Any], context: Any):
            try:
                # Validate event
                user_id = event.get('context', {}).get('sub')
                if not user_id:
                    return publish_error_message('user_id not passed as context in the query header')

                event_body = event.get('body', {})
                if not isinstance(event_body, dict):
                    return publish_error_message('Invalid event body format')

                for param in args:
                    if event_body.get(param) is None:
                        return publish_error_message(f"Mandatory Parameter: {param} is required")

                # Create event object
                e = {
                    **get_environment_variables(),
                    'event_body': event_body,
                    'user_id': user_id,
                }

                return func(event, context, Event(e))
            except Exception as e:
                logger.error(f"Error in process_event: {str(e)}")
                return publish_error_message(e)
        return wrapper
    return decorator

def publish_error_message(
    message: Any,
    env_region: Optional[str] = None,
    env_sns_topic_error_arn: Optional[str] = None
) -> Dict[str, Any]:
    """Publish error message with optional SNS notification"""
    frame = inspect.stack()[1]
    filename = frame.filename.split("/")[-1]
    
    error_message = str(message)
    return_message = {
        "status": "FAILED",
        "message": error_message,
        "filename": f'Cannot run {filename}'
    }
    
    logger.error(f"Error in {filename}: {error_message}")
    logger.error(traceback.format_exc())

    # try:
    #     if env_sns_topic_error_arn:
    #         sns_client = get_boto3_client('sns', env_region or get_environment_variables()['env_region'])
    #         sns_client.publish(
    #             TopicArn=env_sns_topic_error_arn,
    #             Message=repr(message),
    #             Subject=filename
    #         )
    # except Exception as e:
    #     logger.error(f"Failed to publish error message to SNS: {str(e)}")

    return return_message

def publish_success_message(
    message: Any,
    env_region: Optional[str] = None,
    env_sns_topic_success_arn: Optional[str] = None,
    type: str = 'SUCCESS'
) -> Dict[str, Any]:
    """Publish success message with optional SNS notification"""
    frame = inspect.stack()[1]
    filename = frame.filename.split("/")[-1]
    
    success_message = str(message)
    return_message = {
        "status": type,
        "message": success_message,
        "filename": f'FileName: {filename}'
    }
    
    logger.info(f"{type}: {filename} - {success_message}")

    # try:
    #     if env_sns_topic_success_arn:
    #         sns_client = get_boto3_client('sns', env_region or get_environment_variables()['env_region'])
    #         sns_client.publish(
    #             TopicArn=env_sns_topic_success_arn,
    #             Message=repr(message),
    #             Subject=filename
    #         )
    # except Exception as e:
    #     logger.error(f"Failed to publish success message to SNS: {str(e)}")

    return return_message