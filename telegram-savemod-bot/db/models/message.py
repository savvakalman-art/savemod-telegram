from sqlmodel import SQLModel, Field
from typing import Optional

class Message(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    chat_id: int

    content: Optional[str] = None
    type: str

    file_path: Optional[str] = None

    from_username: str
    from_user_id: Optional[int] = None
    from_full_name: Optional[str] = None