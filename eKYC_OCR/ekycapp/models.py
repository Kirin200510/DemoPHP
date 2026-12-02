from datetime import datetime,date
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey,LargeBinary, Boolean,Float
from sqlalchemy.orm import relationship
from flask_login import UserMixin
from enum import Enum as RoleEnum
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from ekycapp import db

class UserRole(RoleEnum):
    ADMIN = 1
    STAFF = 2

class Base(db.Model):
    __abstract__ = True
    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at=Column(DateTime, default=datetime.now,onupdate=datetime.now)

class User(Base, UserMixin):
    username=Column(String(50), unique=True, nullable=False)
    password_hash=Column(String(255), nullable=False)
    full_name=Column(String(100), nullable=False)
    can_use_ocr=Column(Boolean, default=False)
    role=Column(Integer, nullable=False, default=UserRole.STAFF.value)
    is_active=Column(Integer, default=True)
    updated_at=Column(DateTime, default=datetime.now, onupdate=datetime.now)
    ocrlookups=relationship('OCRLookup', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    

class OCRLookup(Base):
    __tablename__ = 'ocrlookup'
    user_id=Column(Integer, ForeignKey('user.id'), nullable=False)
    status=Column(String(50), nullable=False)
    analysis_encrypted=Column(LargeBinary, nullable=True)
    audit=relationship('OCRAuditlog', backref='ocrlookup', uselist=False, lazy=True)
    duration_ms=Column(Float, nullable=True)
    
class OCRAuditlog(Base):
    __tablename__ = 'ocrauditlog'
    lookup_id=Column(Integer, ForeignKey('ocrlookup.id'), nullable=False)
    before_request_id=Column(String(100))
    after_request_id=Column(String(100))
    after_result_code=Column(Integer)
    before_result_code=Column(Integer)
    response_encrypted=Column(LargeBinary, nullable=True)
    ekyc_duration=Column(Float, nullable=True)
    response_code=Column(Integer, nullable=True)


    
