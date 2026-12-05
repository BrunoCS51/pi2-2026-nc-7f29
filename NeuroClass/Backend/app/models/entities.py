from __future__ import annotations
from datetime import datetime,UTC
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from ..core.database import Base
def utc_now(): return datetime.now(UTC).replace(tzinfo=None)

class Institution(Base):
    __tablename__="institutions"; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(120),unique=True); active:Mapped[bool]=mapped_column(Boolean,default=True)
class User(Base):
    __tablename__="users"; __table_args__=(UniqueConstraint("email"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); email:Mapped[str]=mapped_column(String(200)); password_hash:Mapped[str]=mapped_column(String(300)); role:Mapped[str]=mapped_column(String(30)); active:Mapped[bool]=mapped_column(Boolean,default=True)
class Student(Base):
    __tablename__="students"; __table_args__=(UniqueConstraint("institution_id","external_id"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); external_id:Mapped[str]=mapped_column(String(100)); display_name:Mapped[str|None]=mapped_column(String(160),nullable=True)
class Course(Base):
    __tablename__="courses"; __table_args__=(UniqueConstraint("institution_id","code","presentation"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); code:Mapped[str]=mapped_column(String(80)); presentation:Mapped[str]=mapped_column(String(80)); title:Mapped[str|None]=mapped_column(String(160),nullable=True)
class Enrollment(Base):
    __tablename__="enrollments"; __table_args__=(UniqueConstraint("institution_id","student_id","course_id"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); student_id:Mapped[int]=mapped_column(ForeignKey("students.id",ondelete="CASCADE")); course_id:Mapped[int]=mapped_column(ForeignKey("courses.id",ondelete="CASCADE")); status:Mapped[str]=mapped_column(String(30),default="active")
class Period(Base):
    __tablename__="periods"; __table_args__=(UniqueConstraint("institution_id","number"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); number:Mapped[int]=mapped_column(Integer); label_available_period:Mapped[int|None]=mapped_column(Integer,nullable=True)
class ImportBatch(Base):
    __tablename__="imports"; __table_args__=(UniqueConstraint("institution_id","period_number","revision"),UniqueConstraint("institution_id","checksum"))
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); period_number:Mapped[int]=mapped_column(Integer); revision:Mapped[int]=mapped_column(Integer,default=1); checksum:Mapped[str]=mapped_column(String(64)); state:Mapped[str]=mapped_column(String(30)); rows:Mapped[int]=mapped_column(Integer,default=0); artifact_path:Mapped[str|None]=mapped_column(Text,nullable=True); error:Mapped[str|None]=mapped_column(Text,nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now)
class AcademicRecord(Base):
    __tablename__="academic_records"; __table_args__=(UniqueConstraint("institution_id","enrollment_id","period_number","name"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); enrollment_id:Mapped[int]=mapped_column(ForeignKey("enrollments.id",ondelete="CASCADE")); period_number:Mapped[int]=mapped_column(Integer); name:Mapped[str]=mapped_column(String(100)); value:Mapped[str|None]=mapped_column(Text,nullable=True)
class InstitutionalPackage(Base):
    __tablename__="institutional_packages"; __table_args__=(UniqueConstraint("institution_id","version"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); version:Mapped[str]=mapped_column(String(100)); manifest_json:Mapped[str]=mapped_column(Text); checksum:Mapped[str]=mapped_column(String(64)); active:Mapped[bool]=mapped_column(Boolean,default=False)
class ModelVersion(Base):
    __tablename__="model_versions"; __table_args__=(UniqueConstraint("institution_id","kind","version"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); kind:Mapped[str]=mapped_column(String(20)); version:Mapped[int]=mapped_column(Integer); artifact_path:Mapped[str]=mapped_column(Text); checksum:Mapped[str]=mapped_column(String(64)); current:Mapped[bool]=mapped_column(Boolean,default=False); trained_through_period:Mapped[int]=mapped_column(Integer,default=1); threshold:Mapped[float]=mapped_column(Float,default=.5); risk_bands_json:Mapped[str]=mapped_column(Text,default='{}')
class Prediction(Base):
    __tablename__="predictions"; __table_args__=(UniqueConstraint("institution_id","enrollment_id","feature_period","model_version_id"),Index("ix_predictions_tenant_period","institution_id","feature_period"))
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE")); enrollment_id:Mapped[int]=mapped_column(ForeignKey("enrollments.id",ondelete="CASCADE")); feature_period:Mapped[int]=mapped_column(Integer); target_period:Mapped[int]=mapped_column(Integer); score:Mapped[float]=mapped_column(Float); predicted_class:Mapped[int]=mapped_column(Integer); risk_band:Mapped[str]=mapped_column(String(20)); model_version_id:Mapped[int]=mapped_column(ForeignKey("model_versions.id"))
class Outcome(Base):
    __tablename__="outcomes"; __table_args__=(UniqueConstraint("institution_id","enrollment_id","target_period"),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE")); enrollment_id:Mapped[int]=mapped_column(ForeignKey("enrollments.id",ondelete="CASCADE")); target_period:Mapped[int]=mapped_column(Integer); value:Mapped[int|None]=mapped_column(Integer,nullable=True); observed_at_period:Mapped[int|None]=mapped_column(Integer,nullable=True)
class Intervention(Base):
    __tablename__="interventions"
    id:Mapped[int]=mapped_column(primary_key=True)
    institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True)
    enrollment_id:Mapped[int]=mapped_column(ForeignKey("enrollments.id",ondelete="CASCADE"))
    student_id:Mapped[int|None]=mapped_column(ForeignKey("students.id",ondelete="CASCADE"),nullable=True,index=True)
    feature_period:Mapped[int|None]=mapped_column(Integer,nullable=True)
    case_id:Mapped[str|None]=mapped_column(String(40),nullable=True,index=True)
    reason:Mapped[str]=mapped_column(String(200))
    action:Mapped[str|None]=mapped_column(String(200),nullable=True)
    dropout_intention:Mapped[str|None]=mapped_column(String(30),nullable=True)
    notes:Mapped[str|None]=mapped_column(Text,nullable=True)
    created_by:Mapped[int]=mapped_column(ForeignKey("users.id"))
    created_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now)
class Evaluation(Base):
    __tablename__="evaluations"; id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); period_number:Mapped[int]=mapped_column(Integer); model_kind:Mapped[str]=mapped_column(String(20)); metrics_json:Mapped[str]=mapped_column(Text)
class AuditLog(Base):
    __tablename__="audit_logs"; id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey("institutions.id",ondelete="CASCADE"),index=True); user_id:Mapped[int|None]=mapped_column(ForeignKey("users.id"),nullable=True); action:Mapped[str]=mapped_column(String(100)); entity:Mapped[str]=mapped_column(String(80)); entity_id:Mapped[str|None]=mapped_column(String(80),nullable=True); details:Mapped[str|None]=mapped_column(Text,nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now)
class CycleRun(Base):
    __tablename__='cycle_runs'; __table_args__=(UniqueConstraint('institution_id','period_number'),)
    id:Mapped[int]=mapped_column(primary_key=True); institution_id:Mapped[int]=mapped_column(ForeignKey('institutions.id',ondelete='CASCADE'),index=True); period_number:Mapped[int]=mapped_column(Integer); state:Mapped[str]=mapped_column(String(30)); decision:Mapped[str|None]=mapped_column(String(100),nullable=True); marker_json:Mapped[str|None]=mapped_column(Text,nullable=True); error:Mapped[str|None]=mapped_column(Text,nullable=True); started_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now); completed_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
