from pydantic import BaseModel, Field


class Credentials(BaseModel):
    phone: str = Field(min_length=7, max_length=24)
    password: str = Field(min_length=1, max_length=256)


class RegisterAccount(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=24)
    password: str = Field(min_length=10, max_length=256)


class AccountRead(BaseModel):
    id: int
    name: str
    phone: str
    role: str
    is_demo: bool
