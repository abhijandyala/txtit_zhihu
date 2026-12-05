from typing import Optional
from pydantic import BaseModel


class User(BaseModel):
    user_id: str
    email: str
    name: str = ""
    picture: Optional[str] = None
    is_demo: bool = False
