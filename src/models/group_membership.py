from datetime import datetime

from src.extensions import db

ROLE_ADMIN = "Admin"
ROLE_MEMBER = "Member"


# GroupMembership model (FR-11)
class GroupMembership(db.Model):
    __tablename__ = "GroupMemberships"
    __table_args__ = (
        db.UniqueConstraint("group_id", "user_id", name="unique_group_user"),
    )

    membership_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    group_id = db.Column(db.Integer, db.ForeignKey("Groups.group_id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ROLE_MEMBER)
    joined_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    group = db.relationship("Group", back_populates="memberships")
    user = db.relationship("User", lazy="joined")

    # repr
    def __repr__(self):
        return f"<GroupMembership group={self.group_id} user={self.user_id}>"
