from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from models import User, Message


def get_or_create_user(db: Session, telegram_id: int, first_name: str | None, username: str | None) -> User:
    user = db.scalar(select(User).where(User.telegram_id == telegram_id))
    if user:
        user.first_name = first_name
        user.username = username
        return user

    user = User(telegram_id=telegram_id, first_name=first_name, username=username)
    db.add(user)
    db.flush()  # чтобы появился user.id
    return user


def add_message(db: Session, user_id: int, role: str, content: str) -> None:
    db.add(Message(user_id=user_id, role=role, content=content))


def get_last_messages(db: Session, user_id: int, limit: int = 20) -> list[Message]:
    rows = db.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))


def clear_history(db: Session, user_id: int) -> int:
    res = db.execute(delete(Message).where(Message.user_id == user_id))
    return res.rowcount or 0
