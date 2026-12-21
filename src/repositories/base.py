from src.extensions import db


class BaseRepository:
    """Unit-of-work helpers shared by every repository."""

    @staticmethod
    def add(entity):
        db.session.add(entity)
        return entity

    @staticmethod
    def delete(entity):
        db.session.delete(entity)

    @staticmethod
    def flush():
        db.session.flush()

    @staticmethod
    def commit():
        db.session.commit()

    @staticmethod
    def rollback():
        db.session.rollback()
