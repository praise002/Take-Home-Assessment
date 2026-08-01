from sqlalchemy.orm import DeclarativeBase, declared_attr

from src.db.db_naming import metadata


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""

    metadata = metadata

    @declared_attr.directive
    def __tablename__(cls) -> str:
        return cls.__name__.lower()  # User -> "user"
