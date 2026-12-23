from typing import Optional
from sqlmodel import SQLModel

class WorkerCreate(SQLModel):
    name:str 
    phone:str 
    role: str = "worker"

class WorkerRead(SQLModel):
    id:int 
    name:str 
    phone: str
    role: str 
    is_active:bool  

class WorkerUpdate(SQLModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None       