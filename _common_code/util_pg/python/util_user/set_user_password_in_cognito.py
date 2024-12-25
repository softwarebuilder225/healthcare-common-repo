import boto3
import botocore
from util_postgres import publish_error_message, publish_success_message



def set_user_password_permanent(user_email, new_password, env_region, cognito_user_pool_id):
    """
    Sets a permanent password for a user (admin operation)
    """
    try:
        cognito_client = boto3.client('cognito-idp', region_name=env_region)
        
        try:
            # First verify the user exists
            cognito_client.admin_get_user(
                UserPoolId=cognito_user_pool_id,
                Username=user_email
            )
            
            # Set the new password
            cognito_client.admin_set_user_password(
                UserPoolId=cognito_user_pool_id,
                Username=user_email,
                Password=new_password,
                Permanent=True
            )
            
            return publish_success_message(f"Password has been permanently set for user {user_email}")
            
        except cognito_client.exceptions.UserNotFoundException:
            return publish_error_message(f"User {user_email} not found in Cognito")
        except cognito_client.exceptions.InvalidPasswordException:
            return publish_error_message("Password does not meet complexity requirements")
        except Exception as e:
            return publish_error_message(f"Error setting password: {str(e)}")
            
    except Exception as e:
        return publish_error_message(f"Unexpected error: {str(e)}")