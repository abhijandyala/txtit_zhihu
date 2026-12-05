from typing import Optional
from pydantic import BaseModel, Field


class User(BaseModel):
    user_id: str
    email: str
    name: str = ""
    picture: Optional[str] = None
    is_demo: bool = False


class RegisterIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=72)
    name: str = Field("", max_length=100)


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=72)
