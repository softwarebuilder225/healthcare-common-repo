from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Date, Table
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base


#----------------------------------
# User Profile and Contact Page
#----------------------------------

class UserProfile(Base):
    """Extended user information"""
    __tablename__ = "user_profile"
    __table_args__ = (
        UniqueConstraint('user_id', name='uq_user_user_profile'),
        {'schema': 'users'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False, index=True, unique=True)
    
    # Basic Info
    date_of_birth       = Column(Date)
    company_name        = Column(String(255))
    profile_image_url   = Column(String(512))

    # Relationship
    user = relationship("User", back_populates="profile", uselist=False)


# User Contact Information
class UserContact(Base):
    """User contact information"""
    __tablename__ = "user_contact"
    __table_args__ = (
        UniqueConstraint('user_id', name='uq_user_user_contact'),
        {'schema': 'users'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id             = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False, index=True, unique=True)
    
    # Phone Numbers
    phone_primary       = Column(String(50))
    phone_mobile        = Column(String(50))
    phone_work          = Column(String(50))
    
    # Address - Personal
    address_line1       = Column(String(255))
    address_line2       = Column(String(255))
    city                = Column(String(100))
    state               = Column(String(100))
    postal_code         = Column(String(20))
    country             = Column(String(100))
    
    # Address - Work
    work_address_line1  = Column(String(255))
    work_address_line2  = Column(String(255))
    work_city           = Column(String(100))
    work_state          = Column(String(100))
    work_postal_code    = Column(String(20))
    work_country        = Column(String(100))
    
    # Preferred contact method
    preferred_contact   = Column(String(50), default="email")  # email, phone, etc.
    
    # Relationship
    user = relationship("User", back_populates="contact", uselist=False)

#----------------------------------
# User UI/UX Preferences
#----------------------------------
# create a new table for user ui/ux preferences - UserUXPreferences

#----------------------------------------
# User Privacy & Notification Preferences
#----------------------------------------

# Create a new table for user notification preferences - Use LinkedIn as a reference - UserNotificationPreferences
# Create a new table for user privacy preferences - Use LinkedIn as a reference - UserPrivacySettings

