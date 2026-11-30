"""Generic CRUD repository shared by every concrete repository."""

from typing import Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Query methods common to all models.

    Subclasses add only the queries specific to their table; anything that
    makes a decision belongs in a service, not here.
    """

    def __init__(self, model: type[ModelType], db: Session) -> None:
        self.model = model
        self.db = db

    def get(self, entity_id: int) -> ModelType | None:
        return self.db.get(self.model, entity_id)

    def list_all(self) -> list[ModelType]:
        return list(self.db.scalars(select(self.model)).all())

    def count(self) -> int:
        return self.db.scalar(select(func.count()).select_from(self.model)) or 0

    def add(self, entity: ModelType) -> ModelType:
        self.db.add(entity)
        self.db.flush()
        return entity

    def add_all(self, entities: list[ModelType]) -> list[ModelType]:
        self.db.add_all(entities)
        self.db.flush()
        return entities

    def delete(self, entity: ModelType) -> None:
        self.db.delete(entity)
        self.db.flush()
