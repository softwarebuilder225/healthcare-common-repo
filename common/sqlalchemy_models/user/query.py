from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Date, Table
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum
import hashlib
import re

from common.sqlalchemy_models.base_class import Base


class NLQ(Base):
    """Stores user search queries with optimization for quick retrieval"""
    __tablename__ = "queries"
    __table_args__ = (
       UniqueConstraint('query_hash', 'llm_model', 'search_context', name='uq_users_queries'),
        {'schema': 'kitsa'}
    )
    
    id                 = Column(BigInteger, primary_key=True, autoincrement=True)

    normalized_text    = Column(Text, nullable=False)  
    query_hash         = Column(String(64), nullable=False)
    llm_model          = Column(String(100), nullable=False)
    search_context     = Column(String(50), nullable=False)

    expires_at         = Column(DateTime(timezone=True), nullable=True)

    processed_result   = Column(JSONB, nullable=True)  # Processed filters as JSON
    total_searches     = Column(Integer, nullable=True)  # Number of results returned
        
    # Relationships
    query_feedback     = relationship("QueryFeedback", back_populates="nlq", cascade="all, delete-orphan")
    
    @classmethod
    def generate_query_hash(cls, query_text: str) -> str:
        """Generate a hash from the query text after normalization"""
        # Normalize the query
        normalized = cls.normalize_query(query_text)
        # Generate SHA-256 hash
        return hashlib.sha256(normalized.encode('utf-8')).hexdigest()
    
    @staticmethod
    def normalize_query(query_text: str) -> str:
        """Normalize query text for better matching"""
        # Convert to lowercase
        text = query_text.lower()
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove punctuation that doesn't affect meaning
        text = re.sub(r'[,.;:!?]', '', text)
        # Trim whitespace
        return text.strip()

    def __repr__(self):
        return f"<UserQuery(id={self.id}, user_id={self.user_id}, query_hash='{self.query_hash[:8]}...')>"
    



class QueryFeedback(Base):
    """Stores user feedback for search queries"""
    __tablename__ = "query_feedback"
    __table_args__ = (
       UniqueConstraint('query_id', 'user_id', name='uq_users_query_feedback'),
        {'schema': 'kitsa'}
    )
    
    id                 = Column(BigInteger, primary_key=True, autoincrement=True)
    query_id           = Column(BigInteger, ForeignKey("kitsa.queries.id", ondelete="CASCADE"), nullable=False)
    user_id            = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    rating_num         = Column(Integer, nullable=True)
    rating_bool        = Column(Boolean, nullable=True)
    feedback_text      = Column(Text, nullable=True)
    
    # Relationships
    nlq     = relationship("NLQ", back_populates="query_feedback")
    user    = relationship("User", back_populates="query_feedback", uselist=False)
    
    def __repr__(self):
        return f"<QueryFeedback(id={self.id}, query_id={self.query_id}, rating={self.rating})>"