from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError
from app.models import User


class RegistrationForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[DataRequired(), Length(min=3, max=25)]
    )
    email = StringField(
        "Email",
        validators=[DataRequired(), Email()]
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8)]
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password")]
    )
    submit = SubmitField("Sign Up")

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError("That username is already taken.")

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError("That email is already registered.")


class LoginForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[DataRequired(), Email()]
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired()]
    )
    submit = SubmitField("Login")


class AnalysisForm(FlaskForm):
    title = StringField(
        "Analysis Title",
        validators=[DataRequired(), Length(min=3, max=150)]
    )
    analytic_question = TextAreaField(
        "Analytic Question",
        validators=[DataRequired(), Length(min=10)]
    )
    description = TextAreaField(
        "Description / Background",
        validators=[Length(max=1000)]
    )
    submit = SubmitField("Create Analysis Topic")


class HypothesisForm(FlaskForm):
    hypothesis_statement = TextAreaField(
        "Competing Hypothesis",
        validators=[DataRequired(), Length(min=5, max=1000)]
    )
    submit = SubmitField("Save Hypothesis")


class EvidenceForm(FlaskForm):
    evidence_statement = TextAreaField(
        "Evidence Item",
        validators=[DataRequired(), Length(min=5, max=1000)]
    )
    source = StringField(
        "Source / Reference (optional)",
        validators=[Length(max=255)]
    )
    evidence_file = FileField(
        "Attach File (optional)",
        validators=[
            FileAllowed(
                ["jpg", "jpeg", "png", "gif", "pdf", "doc", "docx", "txt"],
                "Allowed file types: jpg, jpeg, png, gif, pdf, doc, docx, txt"
            )
        ]
    )
    submit = SubmitField("Save Evidence")