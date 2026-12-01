from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_company_email(cls, value: EmailStr) -> EmailStr:
        domain = str(value).rsplit("@", 1)[1].casefold()
        if domain != "mohan.com":
            raise ValueError("Email must use the @mohan.com company domain")
        return value


class UserResponse(BaseModel):
    user_id: int
    email: EmailStr
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
