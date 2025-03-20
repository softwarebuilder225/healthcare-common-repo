from sqlalchemy.orm         import DeclarativeBase, relationship
from sqlalchemy             import Column, String, Index, Boolean, Integer, Numeric, ForeignKey, UniqueConstraint, ARRAY, JSON, DateTime, func
from sqlalchemy.dialects    import postgresql

class Base(DeclarativeBase):
    pass


class Workflow(Base):
    __tablename__ = 'kitsa_workflow'
    __table_args__ = (UniqueConstraint('workflow_id', 'stage_type', 'stage_id', 'stage_status_id', name='uq_kitsa_workflow_workflow_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    workflow_id                 = Column(String, primary_key=True)
    stage_type                  = Column(String, primary_key=True)
    stage_id                    = Column(String, primary_key=True)
    stage_status_id             = Column(String, primary_key=True)
    stage_order                 = Column(Integer)
    stage_title                 = Column(String)
    stage_status_order          = Column(Integer)
    stage_status_title          = Column(String)
    stage_status_type           = Column(String)
    init_stage_status           = Column(Boolean)
    exit_stage_status           = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class User(Base):
    __tablename__ = 'kitsa_user'
    __table_args__ = (UniqueConstraint('user_id', name='uq_kitsa_user_user_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    user_id                     = Column(String, primary_key=True)
    user_email                  = Column(String)
    status                      = Column(String)
    first_name                  = Column(String)
    last_name                   = Column(String)
    phone                       = Column(String)
    address1                    = Column(String)
    address2                    = Column(String)
    city                        = Column(String)
    state                       = Column(String)
    zip_code                    = Column(String)
    country_value               = Column(String)
    country_label               = Column(String)
    display_address             = Column(String)
    profile_photo_s3_key        = Column(String)
    preferences                 = Column(postgresql.JSONB, server_default='{}')
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Org(Base):
    __tablename__ = 'kitsa_org'
    __table_args__ = (UniqueConstraint('org_id', name='uq_kitsa_org_org_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    org_unique_name             = Column(String)
    org_type                    = Column(String)
    status                      = Column(String)
    org_user_id                 = Column(String)
    org_name                    = Column(String)
    website                     = Column(String)
    address1                    = Column(String)
    address2                    = Column(String)
    city                        = Column(String)
    state                       = Column(String)
    zip_code                    = Column(String)
    phone                       = Column(String)
    country_value               = Column(String)
    country_label               = Column(String)
    display_address             = Column(String)
    profile_photo_s3_key        = Column(String)
    preferences                 = Column(postgresql.JSONB, server_default='{}')
    volunteer_list_names        = Column(ARRAY(String), server_default='{}')
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())
    default_workflow_id         = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class Group(Base):
    __tablename__ = 'kitsa_group'
    __table_args__ = (UniqueConstraint('group_id', name='uq_kitsa_group_group_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    group_id                    = Column(String, primary_key=True)
    group_name                  = Column(String)
    group_type                  = Column(String)
    org_type                    = Column(String)


class UserActiveConnection(Base):
    __tablename__ = 'kitsa_user_active_connection'
    __table_args__ = {'schema': 'kitsa'}

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    user_id                     = Column(String, ForeignKey(User.user_id), primary_key=True)
    active_org_id               = Column(String)
    active_org_name             = Column(String)
    active_org_type             = Column(String)
    active_group_id             = Column(String)
    active_group_name           = Column(String)
    active_group_type           = Column(String)
    active_display_name         = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class UserOrgGroup(Base):
    __tablename__ = 'kitsa_user_org_group'
    __table_args__ = (UniqueConstraint('user_id', 'org_id', 'group_id', name='uq_kitsa_user_org_group_user_id_org_id_group_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    user_id                     = Column(String, ForeignKey(User.user_id), primary_key=True)
    org_id                      = Column(String, ForeignKey(Org.org_id), primary_key=True)
    group_id                    = Column(String, ForeignKey(Group.group_id), primary_key=True)
    org_name                    = Column(String)
    org_type                    = Column(String)
    group_name                  = Column(String)
    group_type                  = Column(String)


class UserDisplayName(Base):
    __tablename__ = 'kitsa_user_display_name'
    __table_args__ = (UniqueConstraint('user_id', 'org_id', name='uq_kitsa_user_display_name_user_id_org_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    user_id                     = Column(String, ForeignKey(User.user_id), primary_key=True)
    org_id                      = Column(String, ForeignKey(Org.org_id), primary_key=True)
    display_name                = Column(String)


class OrgWorkflow(Base):
    __tablename__ = 'kitsa_org_workflow'
    __table_args__ = (UniqueConstraint('org_id', 'workflow_id', name='uq_kitsa_org_workflow_org_id_workflow_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(Org.org_id), primary_key=True)
    workflow_id                 = Column(String, primary_key=True)
