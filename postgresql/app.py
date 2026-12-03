import re
from typing import Annotated, Literal

import phonenumbers
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from phonenumbers import NumberParseException, PhoneNumberFormat, PhoneNumberType
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import EmployeeDB, UserDB
from .routers.auth import get_current_user, require_admin, router as auth_router
from .routers.files import router as files_router
from .routers.tasks import router as tasks_router

app = FastAPI(title="Employee API with PostgreSQL")

# Local development frontend origins. Add the exact origin of your frontend here.
allowed_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(files_router)
app.include_router(tasks_router)

NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]
IndianPhoneInput = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=7,
        max_length=30,
    ),
]
WorkType = Literal["remote", "work_from_office"]


def commit_employee_changes(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee email or phone number already exists",
        ) from exc


class EmployeeContactFields(BaseModel):
    emp_email: EmailStr | None = None
    phone_number: IndianPhoneInput | None = None

    @field_validator("emp_email")
    @classmethod
    def validate_company_email(cls, value: EmailStr | None) -> EmailStr | None:
        if value is None:
            return value

        domain = str(value).rsplit("@", 1)[1].casefold()
        if domain != "mohan.com":
            raise ValueError("Email must use the @mohan.com company domain")
    
        return value

    @field_validator("phone_number")
    @classmethod
    def validate_indian_mobile_number(
        cls, value: IndianPhoneInput | None
    ) -> str | None:
        if value is None:
            return value

        if value.startswith(("-", "−")):
            raise ValueError("A phone number cannot start with a minus sign; use +91 or a 10-digit number")

        if not re.fullmatch(r"[+0-9().\-\s]+", value):
            raise ValueError(
                "Phone number may contain only digits, spaces, +, parentheses, and hyphens"
            )

        if value.count("(") != value.count(")") or value.count("(") > 1:
            raise ValueError("Phone number parentheses must be balanced")

        if value.count("+") > 1 or ("+" in value and not value.startswith("+")):
            raise ValueError("The + country-code marker can only appear at the start")

        try:
            parsed_number = phonenumbers.parse(value, "IN")
        except NumberParseException as exc:
            raise ValueError("Enter a valid Indian mobile number") from exc

        if not phonenumbers.is_valid_number_for_region(parsed_number, "IN"):
            raise ValueError("Enter a valid Indian mobile number")

        if phonenumbers.number_type(parsed_number) != PhoneNumberType.MOBILE:
            raise ValueError("Enter an Indian mobile number, not a landline")

        return phonenumbers.format_number(parsed_number, PhoneNumberFormat.E164)


# Data the client must provide when creating or fully replacing an employee
class EmployeeData(EmployeeContactFields):
    name: NonEmptyText
    department: NonEmptyText
    salary: int = Field(ge=0)
    location: NonEmptyText
    phone_number: IndianPhoneInput
    work_type: WorkType
    emp_email: EmailStr


class EmployeeCreate(EmployeeData):
    profile_photo_file_id: int | None = Field(default=None, gt=0)
    model_config = ConfigDict(extra="forbid")


# Data accepted when partially updating an employee
class EmployeePatch(EmployeeContactFields):
    name: NonEmptyText | None = None
    department: NonEmptyText | None = None
    salary: int | None = Field(default=None, ge=0)
    location: NonEmptyText | None = None
    phone_number: IndianPhoneInput | None = None
    work_type: WorkType | None = None


# Fields the API sends back to the client
class EmployeeResponse(BaseModel):
    employee_id: int
    name: str
    department: str
    salary: int
    location: str | None = None
    emp_email: str | None = None
    phone_number: str | None = None
    work_type: str | None = None
    profile_photo_file_id: int | None = None
    model_config = ConfigDict(from_attributes=True)


class EmployeePublicResponse(BaseModel):
    employee_id: int
    name: str
    department: str
    location: str | None = None
    work_type: str | None = None
    profile_photo_file_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class EmployeeListResponse(BaseModel):
    items: list[EmployeeResponse | EmployeePublicResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# READ: return all employees
@app.get(
    "/employees",
    response_model=EmployeeListResponse,
    dependencies=[Depends(get_current_user)],
)
def get_employees(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    department: str | None = Query(default=None, min_length=1, max_length=100),
    location: str | None = Query(default=None, min_length=1, max_length=100),
    work_type: WorkType | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    sort_by: Literal[
        "employee_id", "name", "department", "salary", "location", "work_type"
    ] = "employee_id",
    sort_order: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    statement = select(EmployeeDB)
    filters = []

    if department is not None:
        filters.append(EmployeeDB.department.ilike(department.strip()))
    if location is not None:
        filters.append(EmployeeDB.location.ilike(location.strip()))
    if work_type is not None:
        filters.append(EmployeeDB.work_type == work_type)
    if search is not None:
        search_term = f"%{search.strip()}%"
        searchable_columns = [
            EmployeeDB.name,
            EmployeeDB.department,
            EmployeeDB.location,
        ]
        if current_user.role == "admin":
            searchable_columns.append(EmployeeDB.emp_email)
        filters.append(
            or_(*(column.ilike(search_term) for column in searchable_columns))
        )

    if filters:
        statement = statement.where(*filters)

    total = db.scalar(
        select(func.count()).select_from(statement.subquery())
    ) or 0

    sort_columns = {
        "employee_id": EmployeeDB.employee_id,
        "name": EmployeeDB.name,
        "department": EmployeeDB.department,
        "salary": EmployeeDB.salary,
        "location": EmployeeDB.location,
        "work_type": EmployeeDB.work_type,
    }
    if sort_by == "salary" and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can sort employees by salary",
        )
    sort_column = sort_columns[sort_by]
    ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()

    employees = db.scalars(
        statement
        .order_by(ordering)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    if current_user.role == "admin":
        response_items = [EmployeeResponse.model_validate(employee) for employee in employees]
    else:
        response_items = [
            EmployeePublicResponse.model_validate(employee) for employee in employees
        ]

    total_pages = (total + page_size - 1) // page_size
    return {
        "items": response_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


# READ: return one employee by ID
@app.get(
    "/employees/{employee_id}",
    response_model=EmployeeResponse | EmployeePublicResponse,
)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    employee = db.get(EmployeeDB, employee_id)

    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )

    if current_user.role == "admin":
        return EmployeeResponse.model_validate(employee)
    return EmployeePublicResponse.model_validate(employee)


# CREATE: add a new employee
@app.post(
    "/employees",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_employee(
    employee_data: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(require_admin),
):
    existing_email = db.scalar(
        select(EmployeeDB).where(EmployeeDB.emp_email == str(employee_data.emp_email))
    )
    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already assigned to an employee",
        )

    existing_phone = db.scalar(
        select(EmployeeDB).where(
            EmployeeDB.phone_number == employee_data.phone_number
        )
    )
    if existing_phone is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number is already assigned to an employee",
        )

    employee_values = employee_data.model_dump()
    photo_file_id = employee_values.get("profile_photo_file_id")
    if photo_file_id is not None:
        from .models import UploadedFileDB

        photo_file = db.get(UploadedFileDB, photo_file_id)
        if (
            photo_file is None
            or photo_file.content_type not in {"image/png", "image/jpeg"}
            or photo_file.owner_user_id != current_user.user_id
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Profile photo must be an image uploaded by this admin",
            )
    employee_values["emp_email"] = str(employee_data.emp_email)
    employee = EmployeeDB(**employee_values)
    db.add(employee)
    commit_employee_changes(db)
    db.refresh(employee)

    return employee


@app.put(
    "/employees/{employee_id}/profile-photo",
    response_model=EmployeeResponse,
)
def update_employee_profile_photo(
    employee_id: int,
    photo_file_id: int = Query(gt=0),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(require_admin),
):
    from .models import UploadedFileDB

    employee = db.get(EmployeeDB, employee_id)
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    photo_file = db.get(UploadedFileDB, photo_file_id)
    if (
        photo_file is None
        or photo_file.content_type not in {"image/png", "image/jpeg"}
        or photo_file.owner_user_id != current_user.user_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Profile photo must be an image uploaded by this admin",
        )

    employee.profile_photo_file_id = photo_file_id
    commit_employee_changes(db)
    db.refresh(employee)
    return employee


# UPDATE: replace all editable fields
@app.put(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
    dependencies=[Depends(require_admin)],
)
def replace_employee(
    employee_id: int,
    employee_data: EmployeeData,
    db: Session = Depends(get_db),
):
    employee = db.get(EmployeeDB, employee_id)

    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )

    existing_email = db.scalar(
        select(EmployeeDB).where(
            EmployeeDB.emp_email == str(employee_data.emp_email),
            EmployeeDB.employee_id != employee_id,
        )
    )
    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already assigned to another employee",
        )

    existing_phone = db.scalar(
        select(EmployeeDB).where(
            EmployeeDB.phone_number == employee_data.phone_number,
            EmployeeDB.employee_id != employee_id,
        )
    )
    if existing_phone is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number is already assigned to another employee",
        )

    employee.name = employee_data.name
    employee.department = employee_data.department
    employee.salary = employee_data.salary
    employee.location = employee_data.location
    employee.phone_number = employee_data.phone_number
    employee.work_type = employee_data.work_type
    employee.emp_email = str(employee_data.emp_email)

    commit_employee_changes(db)
    db.refresh(employee)

    return employee


# UPDATE: change only the fields provided
@app.patch(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
    dependencies=[Depends(require_admin)],
)
def patch_employee(
    employee_id: int,
    employee_data: EmployeePatch,
    db: Session = Depends(get_db),
):
    employee = db.get(EmployeeDB, employee_id)

    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )

    changes = employee_data.model_dump(exclude_unset=True, exclude_none=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one field to update",
        )

    if "emp_email" in changes:
        existing_email = db.scalar(
            select(EmployeeDB).where(
                EmployeeDB.emp_email == str(changes["emp_email"]),
                EmployeeDB.employee_id != employee_id,
            )
        )
        if existing_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already assigned to another employee",
            )
        changes["emp_email"] = str(changes["emp_email"])

    if "phone_number" in changes:
        existing_phone = db.scalar(
            select(EmployeeDB).where(
                EmployeeDB.phone_number == changes["phone_number"],
                EmployeeDB.employee_id != employee_id,
            )
        )
        if existing_phone is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Phone number is already assigned to another employee",
            )

    for field, value in changes.items():
        setattr(employee, field, value)

    commit_employee_changes(db)
    db.refresh(employee)

    return employee


# DELETE: remove an employee by ID
@app.delete(
    "/employees/{employee_id}",
    dependencies=[Depends(require_admin)],
)
def delete_employee(employee_id: int, db: Session = Depends(get_db)):
    employee = db.get(EmployeeDB, employee_id)

    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )

    db.delete(employee)
    db.commit()

    return {"message": "Employee deleted successfully"}

