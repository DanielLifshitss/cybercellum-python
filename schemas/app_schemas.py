from typing import Optional
from pydantic import BaseModel, EmailStr, Field

class UserIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: Optional[EmailStr] = None

class UserOut(BaseModel):
    id: int
    name: str
    email: Optional[EmailStr]

class SubIn(BaseModel):
    user_id: int
    keyword: str = Field(..., min_length=1, max_length=200)

class SubOut(BaseModel):
    id: int
    user_id: int
    keyword: str

class SubmissionIn(BaseModel):
    text: str = Field(..., min_length=1)

class SubmissionOut(BaseModel):
    id: int
    text: str
    created_at: str

class NotificationOut(BaseModel):
    id: int
    user_id: int
    submission_id: int
    keyword: str
    message: str
    created_at: str

