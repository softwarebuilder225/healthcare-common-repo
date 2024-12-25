import boto3
import botocore
from util_postgres import publish_error_message, publish_success_message

def reset_user_password_in_cognito(user_email, env_region, cognito_user_pool_id):

    try:
        cognito_client = boto3.client('cognito-idp', region_name=env_region)
        
        try:

            user_info = cognito_client.admin_get_user(UserPoolId=cognito_user_pool_id, Username=user_email)
            cognito_id = user_info.get('Username')
            user_status = user_info.get('UserStatus', '')

            if user_status == 'FORCE_CHANGE_PASSWORD':
                try:
                    cognito_client.admin_create_user(
                        UserPoolId      =   cognito_user_pool_id,
                        Username        =   user_email,
                        MessageAction   =   'RESEND',
                        UserAttributes=[
                            {'Name': 'email', 'Value': user_email},
                            {'Name': 'email_verified', 'Value': 'true'}
                        ]
                    )
                    return  {'cognito_id'            : cognito_id,
                             'user_status'           : user_status,
                            'cognito_reset_password' : True}
                
                except Exception as e:
                    return publish_error_message(f"Error resending temporary password: {str(e)}")

            return { 'cognito_id'            : cognito_id,
                     'user_status'           : user_status,
                     'cognito_reset_password': False}
           
        except cognito_client.exceptions.UserNotFoundException:
            return { 'cognito_id'            : None}
        except Exception as e:
            return publish_error_message(f"Error resetting password: {str(e)}")
            
    except Exception as e:
        return publish_error_message(f"Unexpected error: {str(e)}")