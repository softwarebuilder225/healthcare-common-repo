###################################################################################################################################
# Description: This code accepts the org_id, group_id, and new_user_email as input and creates a new user in the Cognito User Pool.
# The email should not have been used before in the DB.
###################################################################################################################################

import re
import boto3, botocore

from util_postgres                  import publish_error_message, publish_success_message


def add_user_in_cognito(new_user_email, env_region, cognito_user_pool_id):
    try:

        cognito_user_created = False

        ################################################
        # Perform validation checks before creating user
        ################################################

        # Check if email is valid
        if not re.match(r"[^@]+@[^@]+\.[^@]+", new_user_email):
            return_msg = publish_error_message("Please enter a valid email addrees")
            return return_msg


        ################################################
        # Add in Cognito
        ################################################

        # Check if user already exists in Cognito
        cognito_id = None
        cognito_client = boto3.client('cognito-idp',region_name = env_region)
        try:
            response_get_user = cognito_client.admin_get_user( UserPoolId=cognito_user_pool_id, Username= new_user_email )
            cognito_id = response_get_user.get('Username')

        except botocore.exceptions.ClientError as error:
            if error.response['Error']['Code'] == 'UserNotFoundException':
                print("User Does Not Exist in Cognito. This code will create user with email id:" + new_user_email)
            else:
                return_msg = publish_error_message("Error encountered when fetching cognito user"+ str(error))
                return return_msg

        # Create User in Cognito if it doesnt exist
        if cognito_id == None:
            try:
                create_user_response = cognito_client.admin_create_user(
                    UserPoolId=cognito_user_pool_id,
                    Username=new_user_email,
                    UserAttributes=[{"Name": "email","Value": new_user_email}, { "Name": "email_verified", "Value": "true" }],
                    DesiredDeliveryMediums=['EMAIL'],
                    )
                
                publish_success_message("User Created in Cognito Successfully")
                cognito_user_created = True

            except Exception as e:
                return_msg = publish_error_message(e)
                return return_msg
    
            cognito_id = create_user_response.get('User').get('Username')

        else: 
            publish_success_message(f"User: {cognito_id} already exists in Cognito")

        return {'cognito_id' : cognito_id,
               'cognito_user_created': cognito_user_created}

    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg