from functools import lru_cache
from app.chat_service import ChatService
from app.database import SessionLocal

@lru_cache
def get_chat_service() -> ChatService:
    return ChatService()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()