from sqlalchemy                     import func, and_

from util_postgres                  import publish_error_message, publish_success_message
from sqlalchemy_models.users        import User, Org, Group, UserActiveConnection, UserOrgGroup, UserDisplayName

def update_user_group(org_id, group_ids, user_id, session, superadmin_allowed = False):
    try:

        #######################################################
        # Perform validation checks before adding user to group
        #######################################################
                
        # Check if org_id in which to add user exists
        org = session.query(Org).filter_by(org_id=org_id).first()
        if org is None :
            return_msg = publish_error_message("Organization ID: " + org_id + " does not exist")
            return return_msg
        
        org_name    = org.org_name
        org_type    = org.org_type

        # Check if user is valid
        user = session.query(User).filter_by(user_id=user_id).first()
        if user is None :
            return_msg = publish_error_message("User ID: " + user_id + " does not exist")
            return return_msg

        ###############################
        # Check if group ids are valid
        ###############################
        valid_groups = session.query(Group).filter(func.lower(Group.org_type)==org_type.lower()).all()
        if superadmin_allowed:
            valid_group_id_list = [rec.group_id for rec in valid_groups]
            valid_group_details = [{'group_id' : rec.group_id, 'group_name' : rec.group_name, 'group_type' : rec.group_type, 'group_org' : rec.org_type } for rec in valid_groups]            
        else:
            valid_group_id_list = [rec.group_id for rec in valid_groups if rec.group_type != 'superadmin'] # No one can add Super Admins using this code
            valid_group_details = [{'group_id' : rec.group_id, 'group_name' : rec.group_name, 'group_type' : rec.group_type, 'group_org' : rec.org_type } for rec in valid_groups if rec.group_type != 'superadmin']

        for group_id in group_ids:
            if group_id not in valid_group_id_list:
                return_msg = publish_error_message(f"Please enter a valid user group. {group_id} is not allowed")
                return return_msg

        ###############################
        # Find users existing details
        ###############################
        user_active_connection  = session.query(UserActiveConnection).filter_by(user_id=user_id)
        user_display_name_query = session.query(UserDisplayName).filter_by(user_id=user_id,org_id = org_id).first()
        user_org_groups         = session.query(UserOrgGroup).filter_by(user_id=user_id,org_id = org_id).all()


        # Find groups to be added and deleted

        user_org_groups_group_ids = [rec.group_id for rec in user_org_groups]
        delete_group_ids = list(set(user_org_groups_group_ids) - set(group_ids))
        if len(delete_group_ids) != 0:
            print("Delete Group IDs: ", delete_group_ids)
            session.query(UserOrgGroup).filter(and_(UserOrgGroup.org_id ==org_id, UserOrgGroup.user_id ==user_id, UserOrgGroup.group_id.in_(delete_group_ids) )).delete()

        # Find groups to be added
        add_group_ids = list(set(group_ids) - set(user_org_groups_group_ids))


        #If User Active Connection Group is not in the list of user groups, then the active connection will be updated
        update_active_connection = False
        init_active_connection   = False
        active_group_id = None

        # If user active connection is none, then add an active connection
        if user_active_connection.first() == None:
            init_active_connection = True
            active_group_id = group_ids[0]
            print("NOTE: Active Connection will be set to ", active_group_id)
        elif user_active_connection.first().active_group_id in delete_group_ids:
            update_active_connection = True
            active_group_id = group_ids[0]
            print("NOTE: Active Connection will be updated to ", active_group_id)
        
       
        if user_display_name_query == None:
            user_display_name = None
        else: 
            user_display_name  = user_display_name_query.display_name
   
        ############################ 
        # Add User Details in DB
        ############################ 
        

        for group in valid_group_details:       
            # Find Group Details
            if group.get('group_id') in add_group_ids:
                print(f"Adding Group: {group.get('group_name')} for User: {user_id} in Org: {org_name}")

                user_org_group = { 'user_id'         : user_id
                                  ,'org_id'          : org_id
                                  ,'group_id'        : group.get('group_id')
                                  ,'org_name'        : org_name
                                  ,'org_type'        : org_type
                                  ,'group_name'      : group.get('group_name')
                                  ,'group_type'      : group.get('group_type')
                                }
                new_user_org_group = UserOrgGroup(**user_org_group)
                session.add(new_user_org_group)

            if (update_active_connection or init_active_connection) and group.get('group_id') == active_group_id:
                active_group_detail = next((item for item in valid_group_details if item.get('group_id') == active_group_id), None)        
                active_connection = {
                    'active_org_id'         : org_id,
                    'active_org_name'       : org_name,
                    'active_org_type'       : org_type,
                    'active_group_id'       : active_group_id,
                    'active_group_name'     : active_group_detail.get('group_name'),
                    'active_group_type'     : active_group_detail.get('group_type'),
                    'active_display_name'   : user_display_name
                }
                if update_active_connection:
                    user_active_connection.update(active_connection)
                elif init_active_connection: 
                    active_connection['user_id'] = user_id
                    session.add(UserActiveConnection(**active_connection))
                    


        session.commit()

        return_msg = publish_success_message(f"Userid: {user_id} added to DB groups {group_ids} successfully")
        return return_msg

    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg
    finally:
        session.close()
