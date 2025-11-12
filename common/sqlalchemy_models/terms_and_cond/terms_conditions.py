"""SQLAlchemy models for Terms & Conditions.

Two tables:
 - terms_conditions_def: Master list of T&C versions
 - terms_conditions_user: User/org acceptance tracking for a specific T&C version

The acceptance table stores a tri-state Boolean (None/True/False) in `tc_accept`:
 - None  : Not responded yet
 - True  : Accepted
 - False : Explicitly rejected

Schema choice: Using the existing `users` schema since these tables relate to users & organizations.
"""

from sqlalchemy import (
	Column,
	BigInteger,
	String,
	Text,
	Boolean,
	ForeignKey,
	UniqueConstraint,
)
from sqlalchemy.orm import relationship

from common.sqlalchemy_models.base_class import Base


class TermsConditionsDef(Base):
	"""Definition of Terms & Conditions versions.

	Fields:
		id (BigInteger PK)
		version (String) - unique semantic or numeric version identifier
		description (Text) - short summary for display/admin UI
		active (Boolean) - whether this version is currently active/presented
		content (Text) - full body (e.g., markdown / HTML)

	Inherits audit columns from CustomBase (created_at, updated_at, ...).
	"""

	__tablename__ = "terms_conditions_def"
	__table_args__ = (
		UniqueConstraint("version", name="uq_tc_def_version"),
		{"schema": "users"},
	)

	id = Column(BigInteger, primary_key=True, autoincrement=True, nullable=False)
	version = Column(String(50), nullable=False)
	description = Column(Text, nullable=True)
	active = Column(Boolean, nullable=False, default=True)
	content = Column(Text, nullable=False)

	# Relationship to user acceptance records
	user_acceptances = relationship(
		"TermsConditionsUser",
		back_populates="terms_def",
		cascade="all, delete-orphan",
	)


class TermsConditionsUser(Base):
	"""User acceptance of a specific Terms & Conditions version.

	Fields:
		id (BigInteger PK)
		tc_id (FK -> terms_conditions_def.id)
		org_id (FK -> users.organizations.id)
		user_id (FK -> users.users.id)
		tc_accept (Boolean, tri-state allowing NULL)

	Notes:
		- Unique constraint on (tc_id, org_id, user_id) prevents duplicate acceptance rows.
		- tc_accept NULL means pending / not answered yet.
	"""

	__tablename__ = "terms_conditions_user"
	__table_args__ = (
		UniqueConstraint("tc_id", "org_id", "user_id", name="uq_tc_user_accept"),
		{"schema": "users"},
	)

	id = Column(BigInteger, primary_key=True, autoincrement=True, nullable=False)
	tc_id = Column(BigInteger, ForeignKey("users.terms_conditions_def.id", ondelete="CASCADE"), nullable=False)
	org_id = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
	user_id = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)

	# Tri-state acceptance: None (not responded), True (accepted), False (rejected)
	tc_accept = Column(Boolean, nullable=True, default=None)

	terms_def = relationship("TermsConditionsDef", back_populates="user_acceptances")
