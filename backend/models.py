from sqlalchemy import Column, Integer, String, Text, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB
from db import Base


class Investigation(Base):
    """SQLAlchemy model representing an RCA Investigation."""
    __tablename__ = "investigations"

    id = Column(Integer, primary_key=True, index=True)
    rca_number = Column(String(30), unique=True, index=True, nullable=True)
    title = Column(String(255), nullable=True)
    batch_number = Column(String(100), nullable=True)
    product_name = Column(String(150), nullable=True)
    process_stage = Column(String(150), nullable=True)
    equipment = Column(String(150), nullable=True)
    date_of_occurrence = Column(String(30), nullable=True)
    severity = Column(String(20), nullable=True)
    description = Column(Text, nullable=True)
    immediate_action = Column(Text, nullable=True)

    # RCA and CAPA analysis sections stored as JSONB
    five_whys = Column(JSONB, nullable=True)
    fishbone = Column(JSONB, nullable=True)
    root_causes = Column(JSONB, nullable=True)
    contributing_factors = Column(JSONB, nullable=True)
    missing_evidence = Column(JSONB, nullable=True)
    capa = Column(JSONB, nullable=True)

    source_text = Column(Text, nullable=True)
    status = Column(String(20), default="draft")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
