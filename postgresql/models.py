from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    func,
)
from .database import Base


class EmployeeDB(Base):
    __tablename__ = "employees"
    __table_args__ = (
        CheckConstraint(
            "work_type IS NULL OR work_type IN ('remote', 'work_from_office')",
            name="ck_employees_work_type",
        ),
    )

    employee_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, nullable=False)
    department = Column(String, nullable=False)
    salary = Column(Integer, nullable=True)
    location = Column(String, nullable=True)
    emp_email = Column(String(254), nullable=True, unique=True, index=True)
    phone_number = Column(String(20), nullable=True, unique=True, index=True)
    work_type = Column(String(30), nullable=True)
    profile_photo_file_id = Column(
        Integer,
        ForeignKey("uploaded_files.file_id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )


class UserDB(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
    )

    user_id = Column(Integer, primary_key=True, index=True)
    email = Column(String(254), nullable=False, unique=True, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    role = Column(String(20), nullable=False, default="user", server_default="user")


class UploadedFileDB(Base):
    __tablename__ = "uploaded_files"
    __table_args__ = (
        CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 5242880",
            name="ck_uploaded_files_size_bytes",
        ),
    )

    file_id = Column(Integer, primary_key=True)
    owner_user_id = Column(
        Integer,
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename = Column(String(255), nullable=False)
    content_type = Column(String(100), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    file_data = Column(LargeBinary, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    
