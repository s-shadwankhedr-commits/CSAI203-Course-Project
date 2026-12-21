from src.extensions import db
from src.models.category import Category
from src.models.expense import Expense
from src.repositories.base import BaseRepository


class CategoryRepository(BaseRepository):
    def get(self, category_id):
        return db.session.get(Category, category_id)

    def available_to(self, user_id, default_first=False):
        """The user's own categories plus the shared defaults."""
        query = Category.query.filter(
            (Category.user_id == user_id) | (Category.isDefault.is_(True)))
        if default_first:
            return query.order_by(Category.isDefault.desc(), Category.category_name).all()
        return query.order_by(Category.category_name).all()

    def get_available(self, category_id, user_id):
        return Category.query.filter(
            Category.category_id == category_id,
            (Category.user_id == user_id) | (Category.isDefault.is_(True))).first()

    def get_owned_or_404(self, category_id, user_id):
        return Category.query.filter_by(
            category_id=category_id, user_id=user_id, isDefault=False).first_or_404()

    def has_expenses(self, category_id):
        return Expense.query.filter_by(category_id=category_id).first() is not None

    def create(self, name, user_id):
        category = Category(category_name=name, isDefault=False, user_id=user_id)
        self.add(category)
        self.commit()
        return category

    def rename(self, category, name):
        category.category_name = name
        self.commit()

    def remove(self, category):
        self.delete(category)
        self.commit()

    def has_defaults(self):
        return Category.query.filter_by(isDefault=True).first() is not None

    def seed_defaults(self, names):
        for name in names:
            self.add(Category(category_name=name, isDefault=True, user_id=None))
        self.commit()


category_repository = CategoryRepository()
