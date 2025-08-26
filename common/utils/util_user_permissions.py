from sqlalchemy.future                  import select
from sqlalchemy                         import and_, or_, update, delete, join


from common.db.dependencies             import DBSession
from common.sqlalchemy_models.user.org  import Organization, OrganizationMember, OrgType, OrganizationRoleType




async def check_org_admin_superadmin(user_id: int, org_id: int, db: DBSession) -> bool:
    """
    Check if a user is an admin or superadmin of a specific organization.
    Returns True if user is admin or superadmin of the org, False otherwise.
    """
    query = (
        select(OrganizationMember.role)
        .where(
            and_(
                OrganizationMember.org_id == org_id,
                OrganizationMember.user_id == user_id,
                or_(
                    OrganizationMember.role == OrganizationRoleType.ADMIN,
                    OrganizationMember.role == OrganizationRoleType.SUPERADMIN
                )
            )
        )
    )
    
    result = await db.execute(query)
    role = result.scalar_one_or_none()
    
    return role is not None

async def check_kitsa_admin_superadmin(user_id: int, db: DBSession) -> bool:
    """
    Check if a user is a Kitsa admin or superadmin using a single query.
    Returns True if user is Kitsa admin or superadmin, False otherwise.
    """
    # Single query with JOIN to check if user is Kitsa admin/superadmin
    query = (
        select(OrganizationMember.role)
        .select_from(
            join(OrganizationMember, Organization, OrganizationMember.org_id == Organization.id)
        )
        .where(
            and_(
                Organization.org_type == OrgType.KITSA,
                OrganizationMember.user_id == user_id,
                or_(
                    OrganizationMember.role == OrganizationRoleType.ADMIN,
                    OrganizationMember.role == OrganizationRoleType.SUPERADMIN
                )
            )
        )
    )
    
    result = await db.execute(query)
    role = result.scalar_one_or_none()
    
    return role is not None


async def check_org_admin_status(user_id: int, org_id: int, db: DBSession) -> tuple[bool, bool]:
    """
    Check if a user is an admin or superadmin of a specific organization.
    Returns (is_admin, is_superadmin) where:
    - is_admin: True if user has admin role (but not superadmin)
    - is_superadmin: True if user has superadmin role
    """
    query = (
        select(OrganizationMember.role)
        .where(
            and_(
                OrganizationMember.org_id == org_id,
                OrganizationMember.user_id == user_id,
                or_(
                    OrganizationMember.role == OrganizationRoleType.ADMIN,
                    OrganizationMember.role == OrganizationRoleType.SUPERADMIN
                )
            )
        )
    )
    
    result = await db.execute(query)
    role = result.scalar_one_or_none()
    
    if role == OrganizationRoleType.SUPERADMIN:
        return False, True  # is_admin=False, is_superadmin=True
    elif role == OrganizationRoleType.ADMIN:
        return True, False  # is_admin=True, is_superadmin=False
    else:
        return False, False  # is_admin=False, is_superadmin=False


async def check_kitsa_admin_status(user_id: int, db: DBSession) -> tuple[bool, bool]:
    """
    Check if a user is an admin or superadmin of the Kitsa organization.
    Returns (is_admin, is_superadmin) where:
    - is_admin: True if user has admin role (but not superadmin)
    - is_superadmin: True if user has superadmin role
    """
    query = (
        select(OrganizationMember.role)
        .select_from(
            join(OrganizationMember, Organization, OrganizationMember.org_id == Organization.id)
        )
        .where(
            and_(
                Organization.org_type == OrgType.KITSA,
                OrganizationMember.user_id == user_id,
                or_(
                    OrganizationMember.role == OrganizationRoleType.ADMIN,
                    OrganizationMember.role == OrganizationRoleType.SUPERADMIN
                )
            )
        )
    )
    
    result = await db.execute(query)
    role = result.scalar_one_or_none()
    
    if role == OrganizationRoleType.SUPERADMIN:
        return False, True  # is_admin=False, is_superadmin=True
    elif role == OrganizationRoleType.ADMIN:
        return True, False  # is_admin=True, is_superadmin=False
    else:
        return False, False  # is_admin=False, is_superadmin=False