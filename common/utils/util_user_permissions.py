from sqlalchemy.future                  import select
from sqlalchemy                         import and_, or_, update, delete


from common.db.dependencies             import DBSession
from common.sqlalchemy_models.user.org  import Organization, OrganizationMember, OrgType, OrganizationRoleType




async def check_kitsa_user_permissions(user_id: int, org_id: int, db: DBSession, require_admin: bool = True):
    """
    Check if a user has permissions to manage organization users.
    Returns (has_permission, is_kitsa_admin, is_kitsa_superadmin).
    """
    has_permission = False
    is_kitsa_admin = False
    is_kitsa_superadmin = False
    
    # Case 1: Check if user is a Kitsa admin/superadmin
    kitsa_org_query = select(Organization).where(Organization.org_type == OrgType.KITSA)
    kitsa_result = await db.execute(kitsa_org_query)
    kitsa_org = kitsa_result.scalars().first()
    
    if kitsa_org:
        kitsa_admin_query = select(OrganizationMember).where(
            and_(
                OrganizationMember.org_id == kitsa_org.id,
                OrganizationMember.user_id == user_id
            )
        )
        kitsa_admin_result = await db.execute(kitsa_admin_query)
        kitsa_member = kitsa_admin_result.scalars().first()
        
        if kitsa_member:
            if kitsa_member.role == OrganizationRoleType.SUPERADMIN:
                has_permission = True
                is_kitsa_admin = True
                is_kitsa_superadmin = True
            elif kitsa_member.role == OrganizationRoleType.ADMIN:
                has_permission = True
                is_kitsa_admin = True
    
    # Case 2: Check if user is an admin of the specific organization
    if not has_permission and require_admin:
        org_admin_query = select(OrganizationMember).where(
            and_(
                OrganizationMember.org_id == org_id,
                OrganizationMember.user_id == user_id,
                or_(
                    OrganizationMember.role == OrganizationRoleType.ADMIN,
                    OrganizationMember.role == OrganizationRoleType.SUPERADMIN
                )
            )
        )
        org_admin_result = await db.execute(org_admin_query)
        is_org_admin = org_admin_result.scalars().first()
        
        if is_org_admin:
            has_permission = True
    
    return has_permission, is_kitsa_admin, is_kitsa_superadmin
