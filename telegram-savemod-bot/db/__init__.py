from sqlmodel import SQLModel, create_engine

from db.models.message import Message

engine = create_engine("sqlite:///database.db")

def init():
    SQLModel.metadata.create_all(engine)