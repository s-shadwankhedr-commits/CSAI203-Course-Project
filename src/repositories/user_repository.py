from src.extensions import db
from src.models.user import User
from src.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    def get(self, user_id):
        return db.session.get(User, user_id)

    def get_by_email(self, email):
        return User.query.filter_by(email=email).first()

    def create(self, full_name, email, raw_password):
        user = User(full_name=full_name, email=email)
        user.set_password(raw_password)
        self.add(user)
        self.commit()
        return user


user_repository = UserRepository()
