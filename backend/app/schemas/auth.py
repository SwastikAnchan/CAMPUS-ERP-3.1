from app.core.cohorts import normalize_branch, normalize_section, normalize_semester
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from typing import Optional
from app.utils.enums import UserRole


class CaptchaResponse(BaseModel):
    captcha_id: str = ""
    captcha_image: str


class Token(BaseModel):
    office: str = ""
    workspaces:list[str]=[]
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str
    user_id: int
    full_name: Optional[str] = None
    account_label: Optional[str] = None
    identifier: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    college_id: Optional[str] = None
    roll_number: Optional[str] = None
    branch: Optional[str] = None
    section: Optional[str] = None
    semester: Optional[int] = None
    year: Optional[int] = None




class TokenData(BaseModel):
    sub: Optional[str] = None
    role: Optional[str] = None


class LoginRequest(BaseModel):
    otp: str = Field(default="", max_length=6)
    username: Optional[str] = None
    identifier: Optional[str] = None
    password: str = Field(min_length=1, max_length=128)
    captcha_id: str
    captcha_solution: str
    designation: Optional[str] = None


class RegisterRequest(BaseModel):
    username: Optional[str] = None
    identifier: Optional[str] = None
    email: EmailStr
    phone: Optional[str] = None
    password: str | None = Field(default=None, min_length=12, max_length=128)
    role: UserRole = UserRole.STUDENT
    captcha_id: str = ""
    captcha_solution: str = ""

    # Student specific fields
    full_name: Optional[str] = None
    enrollment_number: Optional[str] = None
    branch: Optional[str] = "Computer Science & Engineering"
    semester: Optional[int] = Field(default=1, ge=1, le=12)
    section: Optional[str] = "A"

    @field_validator("semester", mode="before")
    @classmethod
    def valid_semester(cls, value):
        return normalize_semester(value) if value is not None else None

    @model_validator(mode="after")
    def normalize_student_cohort(self):
        if self.role == UserRole.STUDENT:
            self.branch = normalize_branch(self.branch or "")
            self.section = normalize_section(self.section or "")
        return self

    # Faculty specific fields
    employee_id: Optional[str] = None
    department: Optional[str] = "Computer Science & Engineering"
    designation: Optional[str] = "Professor"


class UserResponse(BaseModel):
    office: str = ""
    workspaces:list[str]=[]
    id: int
    username: str
    email: str
    phone: Optional[str] = None
    role: UserRole
    is_active: bool
    full_name: Optional[str] = None
    account_label: Optional[str] = None
    identifier: Optional[str] = None
    college_id: Optional[str] = None
    roll_number: Optional[str] = None
    branch: Optional[str] = None
    section: Optional[str] = None
    semester: Optional[int] = None
    year: Optional[int] = None

    class Config:
        from_attributes = True


class ForgotPasswordRequest(BaseModel):
    channel: str = "EMAIL"  # 'EMAIL' or 'PHONE'
    destination: str  # email address or phone number
    captcha_id: Optional[str] = None
    captcha_solution: Optional[str] = None


class VerifyResetCodeRequest(BaseModel):
    destination: str
    code: str


class PasswordChange(BaseModel):
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_strength(cls, value):
        if not any(character.isalpha() for character in value) or not any(character.isdigit() for character in value):
            raise ValueError("Include at least one letter and one number.")
        return value


class ResetPasswordRequest(PasswordChange):
    destination: str
    code: str


class ChangePasswordRequest(PasswordChange):
    current_password: str = Field(min_length=1, max_length=128)
