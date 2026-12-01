import hmac
import os
import re
from typing import Annotated, Literal

import phonenumbers
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi import Header
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from phonenumbers import NumberParseException, PhoneNumberFormat, PhoneNumberType
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth_schemas import TokenResponse, UserCreate, UserResponse
from .database import get_db
from .models import EmployeeDB, UserDB
from .security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

app = FastAPI(title="Employee API with PostgreSQL")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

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
            detail="Employee ID, email, or phone number already exists",
        ) from exc


@app.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    admin_invite_key: str | None = Header(default=None, alias="X-Admin-Invite-Key"),
):
    if user_data.role == "admin":
        expected_key = os.getenv("ADMIN_INVITE_KEY")
        if (
            not expected_key
            or not admin_invite_key
            or not hmac.compare_digest(admin_invite_key, expected_key)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="A valid admin invite key is required to create an admin account",
            )

    email = str(user_data.email)
    existing_user = db.scalar(select(UserDB).where(UserDB.email == email))

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = UserDB(
        email=email,
        hashed_password=hash_password(user_data.password),
        role=user_data.role,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc

    db.refresh(user)
    return user


@app.post("/auth/token", response_model=TokenResponse)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(UserDB).where(UserDB.email == form_data.username))

    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive",
        )

    access_token = create_access_token(subject=user.email)
    return {"access_token": access_token, "token_type": "bearer"}


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Session = Depends(get_db),
) -> UserDB:
    try:
        payload = decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    email = payload.get("sub")
    if not isinstance(email, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.scalar(select(UserDB).where(UserDB.email == email))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account for this token no longer exists",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive",
        )

    return user


@app.get("/auth/me", response_model=UserResponse)
def read_current_user(current_user: UserDB = Depends(get_current_user)):
    return current_user


def require_admin(current_user: UserDB = Depends(get_current_user)) -> UserDB:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )
    return current_user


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


# Data required to create an employee; the client supplies the ID
class EmployeeCreate(EmployeeData):
    employee_id: int = Field(gt=0)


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
    model_config = ConfigDict(from_attributes=True)


# READ: return all employees
@app.get(
    "/employees",
    response_model=list[EmployeeResponse],
    dependencies=[Depends(get_current_user)],
)
def get_employees(db: Session = Depends(get_db)):
    statement = select(EmployeeDB)
    return db.scalars(statement).all()


# READ: return one employee by ID
@app.get(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
    dependencies=[Depends(get_current_user)],
)
def get_employee(employee_id: int, db: Session = Depends(get_db)):
    employee = db.get(EmployeeDB, employee_id)

    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )

    return employee


# CREATE: add a new employee
@app.post(
    "/employees",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_current_user)],
)
def create_employee(employee_data: EmployeeCreate, db: Session = Depends(get_db)):
    existing_employee = db.get(EmployeeDB, employee_data.employee_id)

    if existing_employee is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee ID already exists",
        )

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
    employee_values["emp_email"] = str(employee_data.emp_email)
    employee = EmployeeDB(**employee_values)
    db.add(employee)
    commit_employee_changes(db)
    db.refresh(employee)

    return employee


# UPDATE: replace all editable fields
@app.put(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
    dependencies=[Depends(get_current_user)],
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
    dependencies=[Depends(get_current_user)],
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
