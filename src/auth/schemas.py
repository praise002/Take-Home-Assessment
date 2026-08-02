from pydantic import BaseModel, EmailStr, Field, field_validator

from src.core.schemas import SuccessResponse

ACCESS_TOKEN_EXAMPLE = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIn0.example"
)
REFRESH_TOKEN_EXAMPLE = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCJ9.example"
)
UUID_EXAMPLE = "123e4567-e89b-12d3-a456-426614174000"
EMAIL_EXAMPLE = "test@gmail.com"
SUCCESS_EXAMPLE = "success"
FAILURE_EXAMPLE = "failure"


class EmailNormalizedModel(BaseModel):
    """Base for any schema that accepts an email — lowercases it consistently
    so `Amaka@Kuda.com` and `amaka@kuda.com` always resolve to the same row."""

    email: EmailStr

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class LoginRequest(EmailNormalizedModel):
    password: str = Field(min_length=8)


class TokenPairData(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenPairResponse(SuccessResponse[TokenPairData]):
    message: str = "Login successful"


class MessageResponse(BaseModel):
    status: str = SUCCESS_EXAMPLE
    message: str
