import os
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Integer, DateTime, JSON, Boolean, Float, Text, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import enum

# Get database URL from environment or default to SQLite for local development
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://user:password@db:5432/meeting_db")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class ProcessingStatus(enum.Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class Meeting(Base):
    """
    Model for tracked meetings and their extraction results.
    """
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(String, index=True)
    meeting_uuid = Column(String, unique=True, index=True)
    topic = Column(String)
    host_email = Column(String, index=True)
    status = Column(SQLEnum(ProcessingStatus), default=ProcessingStatus.QUEUED)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)
    
    # AI Results
    action_items = Column(JSON, nullable=True)
    total_cost = Column(Float, default=0.0)
    escalated = Column(Boolean, default=False)
    error_message = Column(Text, nullable=True)

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
