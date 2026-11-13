from pydantic import BaseModel


class UserResponse(BaseModel):
  id: int
  username: str
  nombres: str
  apellidos: str
  is_active: bool
  role_id: int

class UserOptionResponse(BaseModel):
  id: int
  username: str

