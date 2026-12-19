from datetime import datetime

from src.extensions import db

STATUS_RECORDED = "Recorded"


# Settlement model (FR-16)
class Settlement(db.Model):
    __tablename__ = "Settlements"

    settlement_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    group_id = db.Column(db.Integer, db.ForeignKey("Groups.group_id"), nullable=False)
    payer_user_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=False)
    receiver_user_id = db.Column(db.Integer, db.ForeignKey("Users.user_id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    settlement_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default=STATUS_RECORDED)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    payer = db.relationship("User", foreign_keys=[payer_user_id], lazy="joined")
    receiver = db.relationship("User", foreign_keys=[receiver_user_id], lazy="joined")

    # repr
    def __repr__(self):
        return f"<Settlement {self.payer_user_id}->{self.receiver_user_id}: {self.amount}>"
