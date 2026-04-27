from datetime import datetime, timezone
from flask_login import UserMixin
from app import db, login_manager


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(25), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)

    analyses = db.relationship("Analysis", backref="author", lazy=True)
    hypotheses = db.relationship("Hypothesis", backref="author", lazy=True)
    evidence_items = db.relationship("Evidence", backref="author", lazy=True)
    ratings = db.relationship("Rating", backref="author", lazy=True)
    audit_logs = db.relationship("AuditLog", backref="user", lazy=True)

    def __repr__(self):
        return f"User('{self.username}', '{self.email}')"


class Analysis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    analytic_question = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    hypotheses = db.relationship(
        "Hypothesis",
        backref="analysis",
        lazy=True,
        cascade="all, delete-orphan"
    )

    evidence_items = db.relationship(
        "Evidence",
        backref="analysis",
        lazy=True,
        cascade="all, delete-orphan"
    )

    audit_logs = db.relationship(
        "AuditLog",
        backref="analysis",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"Analysis('{self.title}', '{self.created_at}')"


class Hypothesis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    statement = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    analysis_id = db.Column(db.Integer, db.ForeignKey("analysis.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    ratings = db.relationship(
        "Rating",
        backref="hypothesis",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"Hypothesis('{self.id}', '{self.created_at}')"


class Evidence(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    statement = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(255), nullable=True)
    file_name = db.Column(db.String(255), nullable=True)
    file_path = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    analysis_id = db.Column(db.Integer, db.ForeignKey("analysis.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    ratings = db.relationship(
        "Rating",
        backref="evidence",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"Evidence('{self.id}', '{self.created_at}')"


class Rating(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    value = db.Column(db.Integer, nullable=False)  # -1, 0, 1
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    analysis_id = db.Column(db.Integer, db.ForeignKey("analysis.id"), nullable=False)
    hypothesis_id = db.Column(db.Integer, db.ForeignKey("hypothesis.id"), nullable=False)
    evidence_id = db.Column(db.Integer, db.ForeignKey("evidence.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            "hypothesis_id",
            "evidence_id",
            name="unique_hypothesis_evidence_rating"
        ),
    )

    def __repr__(self):
        return f"Rating('{self.value}')"


class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(100), nullable=False)
    target_type = db.Column(db.String(100), nullable=False)
    target_id = db.Column(db.Integer, nullable=False)
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    analysis_id = db.Column(db.Integer, db.ForeignKey("analysis.id"), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    def __repr__(self):
        return f"AuditLog('{self.action}', '{self.target_type}', '{self.created_at}')"