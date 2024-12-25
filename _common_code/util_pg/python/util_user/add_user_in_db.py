###################################################################################################################################
# Description: This code accepts the org_id, group_id, and new_user_email as input and creates a new user in the Cognito User Pool.
# The email should not have been used before in the DB.
###################################################################################################################################

import re
from sqlalchemy                     import func

from util_postgres                  import publish_error_message, publish_success_message
from sqlalchemy_models.users        import User


def add_user_in_db(cognito_id, new_user_email, session):

    user_created_in_db = False
    try:

        ################################################
        # Perform validation checks before creating user
        ################################################

        # Check if email is valid
        if not re.match(r"[^@]+@[^@]+\.[^@]+", new_user_email):
            return_msg = publish_error_message("Please enter a valid email address")
            return return_msg

        # Check if User Email is unique across the DB
        user_email_check = session.query(User).filter(func.lower(User.user_email) == func.lower(new_user_email)).count()
        if user_email_check > 0:
            publish_success_message(f"NOTE: Email ID {new_user_email} already exists in DB. User not added.")
            return {'user_id'               : cognito_id,
                    'user_created_in_db'    : user_created_in_db
                   }

        # Check if user already exists in DB
        user = session.query(User).filter_by(user_id=cognito_id).first()
        if user != None:
            publish_success_message(f"NOTE: Cognito ID {cognito_id} already exists in DB. User not added. ")
            return {'user_id'               : cognito_id,
                    'user_created_in_db'    : user_created_in_db
                    }

        ################################################
        # Add in PG DB
        ################################################

        # Add user info in Users Table
        user_info = {
            'user_id'                   : cognito_id,
            'user_email'                : new_user_email,
            'status'                    : 'active',
        }
        new_user = User(**user_info)
        session.add(new_user)

        session.commit()

        return {'user_id'               : cognito_id,
                'user_created_in_db'    : True
                }

    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg