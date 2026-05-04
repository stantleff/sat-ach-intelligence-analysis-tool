import os
from uuid import uuid4

from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.utils import secure_filename

from app import db, bcrypt
from app.forms import (
    RegistrationForm,
    LoginForm,
    AnalysisForm,
    HypothesisForm,
    EvidenceForm,
)
from app.models import User, Analysis, Hypothesis, Evidence, Rating, AuditLog

main = Blueprint("main", __name__)


# -----------------------------
# Helpers
# -----------------------------
def save_uploaded_file(file_storage):
    if not file_storage or not file_storage.filename:
        return None, None

    original_filename = secure_filename(file_storage.filename)
    file_ext = os.path.splitext(original_filename)[1]
    unique_filename = f"{uuid4().hex}{file_ext}"
    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], unique_filename)

    file_storage.save(save_path)
    return original_filename, f"uploads/{unique_filename}"


def delete_uploaded_file(relative_path):
    if not relative_path:
        return

    absolute_path = os.path.join(current_app.static_folder, relative_path)
    if os.path.exists(absolute_path):
        os.remove(absolute_path)


def log_action(user_id, action, target_type, target_id, analysis_id=None, details=None):
    entry = AuditLog(
        user_id=user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        analysis_id=analysis_id,
        details=details,
    )
    db.session.add(entry)


def build_analysis_context(analysis):
    hypotheses = Hypothesis.query.filter_by(
        analysis_id=analysis.id
    ).order_by(Hypothesis.created_at.asc()).all()

    evidence_items = Evidence.query.filter_by(
        analysis_id=analysis.id
    ).order_by(Evidence.created_at.asc()).all()

    ratings = Rating.query.filter_by(analysis_id=analysis.id).all()
    ratings_map = {(r.evidence_id, r.hypothesis_id): r for r in ratings}

    hypothesis_scores = []
    for hypothesis in hypotheses:
        hypothesis_ratings = [r for r in ratings if r.hypothesis_id == hypothesis.id]
        total_score = sum(r.value for r in hypothesis_ratings)
        rated_cells = len(hypothesis_ratings)

        support_count = len([r for r in hypothesis_ratings if r.value == 1])
        contradict_count = len([r for r in hypothesis_ratings if r.value == -1])
        neutral_count = len([r for r in hypothesis_ratings if r.value == 0])

        hypothesis_scores.append(
            {
                "hypothesis": hypothesis,
                "score": total_score,
                "rated_cells": rated_cells,
                "support_count": support_count,
                "contradict_count": contradict_count,
                "neutral_count": neutral_count,
            }
        )

    hypothesis_scores.sort(key=lambda item: item["score"], reverse=True)

    audit_logs = (
        AuditLog.query.filter_by(analysis_id=analysis.id)
        .order_by(AuditLog.created_at.desc())
        .limit(20)
        .all()
    )

    return hypotheses, evidence_items, ratings_map, hypothesis_scores, audit_logs


def generate_ai_summary_data(analysis):
    hypotheses, evidence_items, ratings_map, hypothesis_scores, _audit_logs = build_analysis_context(analysis)

    if not hypotheses or not evidence_items:
        return {
            "top_hypothesis": None,
            "top_score": None,
            "supporting_evidence": [],
            "contradicting_evidence": [],
            "neutral_evidence": [],
            "close_competitor": None,
            "summary_text": (
                "The current analysis does not yet contain enough structured input to support an analytic summary. "
                "Additional hypotheses, evidence entries, and matrix ratings are needed before a defensible assessment can be generated."
            ),
            "confidence_assessment": "Insufficient data",
            "recommended_next_step": (
                "Expand the analysis by adding competing hypotheses, relevant evidence, and evidence-to-hypothesis ratings."
            ),
        }

    if not hypothesis_scores:
        return {
            "top_hypothesis": None,
            "top_score": None,
            "supporting_evidence": [],
            "contradicting_evidence": [],
            "neutral_evidence": [],
            "close_competitor": None,
            "summary_text": (
                "The analysis includes hypotheses and evidence, but the matrix has not yet been scored. "
                "Without saved ratings, the system cannot determine relative support among the competing explanations."
            ),
            "confidence_assessment": "Insufficient scoring data",
            "recommended_next_step": (
                "Complete and save the ACH matrix so the system can assess comparative support and contradiction."
            ),
        }

    top_item = hypothesis_scores[0]
    top_hypothesis = top_item["hypothesis"]
    top_score = top_item["score"]

    close_competitor = None
    if len(hypothesis_scores) > 1:
        second_item = hypothesis_scores[1]
        if abs(top_item["score"] - second_item["score"]) <= 1:
            close_competitor = second_item["hypothesis"]

    supporting_evidence = []
    contradicting_evidence = []
    neutral_evidence = []

    for evidence in evidence_items:
        rating = ratings_map.get((evidence.id, top_hypothesis.id))
        if not rating:
            continue

        if rating.value == 1:
            supporting_evidence.append(evidence)
        elif rating.value == -1:
            contradicting_evidence.append(evidence)
        elif rating.value == 0:
            neutral_evidence.append(evidence)

    if close_competitor:
        confidence_assessment = "Moderate confidence"
    elif contradicting_evidence and len(contradicting_evidence) >= len(supporting_evidence):
        confidence_assessment = "Low to moderate confidence"
    elif top_score >= 2 and len(supporting_evidence) > len(contradicting_evidence):
        confidence_assessment = "Moderate to high confidence"
    else:
        confidence_assessment = "Moderate confidence"

    summary_parts = []

    summary_parts.append(
        f"Based on the current matrix, the hypothesis receiving the strongest overall support is "
        f"'{top_hypothesis.statement}'."
    )

    summary_parts.append(
        f"This hypothesis currently holds a total score of {top_score}, reflecting the balance of supporting, neutral, "
        f"and contradicting ratings applied across the available evidence."
    )

    if supporting_evidence:
        summary_parts.append(
            f"The current assessment is supported by {len(supporting_evidence)} evidence item(s), which indicates that "
            f"multiple parts of the record are aligning in favor of this explanation."
        )

    if contradicting_evidence:
        summary_parts.append(
            f"At the same time, {len(contradicting_evidence)} evidence item(s) contradict the leading hypothesis, "
            f"which means the result should not be treated as final or unquestionable."
        )

    if neutral_evidence:
        summary_parts.append(
            f"There are also {len(neutral_evidence)} neutral evidence item(s), suggesting that part of the information "
            f"environment does not yet clearly discriminate among the competing hypotheses."
        )

    if close_competitor:
        summary_parts.append(
            f"The margin between the top-ranked hypothesis and the next strongest competitor is narrow, which suggests "
            f"the current analytic picture remains contestable."
        )
    else:
        summary_parts.append(
            f"No equally close competing hypothesis is currently evident in the score distribution, which strengthens "
            f"the relative standing of the top-ranked explanation."
        )

    summary_parts.append(
        f"Overall, this produces a {confidence_assessment.lower()} judgment rather than a definitive conclusion, and "
        f"the result should be interpreted as structured analytic support rather than automated certainty."
    )

    summary_text = " ".join(summary_parts)

    if close_competitor:
        recommended_next_step = (
            "Prioritize collection or review of evidence that can more clearly distinguish the leading hypothesis from "
            "its closest competitor."
        )
    elif contradicting_evidence:
        recommended_next_step = (
            "Examine the contradicting evidence in greater detail to determine whether it reflects genuine weakness in "
            "the leading hypothesis or incomplete contextual interpretation."
        )
    elif neutral_evidence:
        recommended_next_step = (
            "Focus on gathering or refining evidence that reduces the number of neutral assessments and improves "
            "discrimination across hypotheses."
        )
    else:
        recommended_next_step = (
            "The current matrix supports the top-ranked hypothesis, but continued review and additional evidence are "
            "still recommended before final analytic judgment."
        )

    return {
        "top_hypothesis": top_hypothesis,
        "top_score": top_score,
        "supporting_evidence": supporting_evidence,
        "contradicting_evidence": contradicting_evidence,
        "neutral_evidence": neutral_evidence,
        "close_competitor": close_competitor,
        "summary_text": summary_text,
        "confidence_assessment": confidence_assessment,
        "recommended_next_step": recommended_next_step,
    }


# -----------------------------
# Home
# -----------------------------
@main.route("/")
@main.route("/home")
def home():
    analyses = []
    if current_user.is_authenticated:
        analyses = Analysis.query.order_by(Analysis.created_at.desc()).all()

    return render_template("home.html", title="Home", analyses=analyses)


# -----------------------------
# Auth
# -----------------------------
@main.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = RegistrationForm()
    if form.validate_on_submit():
        hashed_pw = bcrypt.generate_password_hash(form.password.data).decode("utf-8")

        user = User(
            username=form.username.data,
            email=form.email.data,
            password=hashed_pw,
        )
        db.session.add(user)
        db.session.commit()

        log_action(
            user_id=user.id,
            action="register_user",
            target_type="User",
            target_id=user.id,
            details=f"New user registered: {user.username}",
        )
        db.session.commit()

        flash("Account created. Please log in.", "success")
        return redirect(url_for("main.login"))

    return render_template("register.html", title="Register", form=form)


@main.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()

        if user and bcrypt.check_password_hash(user.password, form.password.data):
            login_user(user)
            flash("You have been logged in successfully.", "success")
            return redirect(url_for("main.home"))

        flash("Login failed. Please check your email and password.", "danger")

    return render_template("login.html", title="Login", form=form)


@main.route("/logout")
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.home"))


# -----------------------------
# Analysis
# -----------------------------
@main.route("/analysis/new", methods=["GET", "POST"])
@login_required
def create_analysis():
    form = AnalysisForm()

    if form.validate_on_submit():
        analysis = Analysis(
            title=form.title.data,
            analytic_question=form.analytic_question.data,
            description=form.description.data,
            author=current_user,
        )
        db.session.add(analysis)
        db.session.commit()

        log_action(
            user_id=current_user.id,
            action="create_analysis",
            target_type="Analysis",
            target_id=analysis.id,
            analysis_id=analysis.id,
            details=f"Created analysis topic: {analysis.title}",
        )
        db.session.commit()

        flash("Analysis topic created successfully.", "success")
        return redirect(url_for("main.home"))

    return render_template("create_analysis.html", title="New Analysis", form=form)


@main.route("/analysis/<int:analysis_id>/delete", methods=["POST"])
@login_required
def delete_analysis(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)
    analysis_title = analysis.title

    evidence_items = Evidence.query.filter_by(analysis_id=analysis.id).all()

    for evidence in evidence_items:
        if evidence.file_path:
            delete_uploaded_file(evidence.file_path)

    Rating.query.filter_by(analysis_id=analysis.id).delete()
    AuditLog.query.filter_by(analysis_id=analysis.id).delete()
    Evidence.query.filter_by(analysis_id=analysis.id).delete()
    Hypothesis.query.filter_by(analysis_id=analysis.id).delete()

    db.session.delete(analysis)
    db.session.commit()

    flash(f"Analysis topic '{analysis_title}' was deleted successfully.", "info")
    return redirect(url_for("main.home"))


@main.route("/analysis/<int:analysis_id>", methods=["GET", "POST"])
@login_required
def analysis_detail(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)
    hypothesis_form = HypothesisForm()
    evidence_form = EvidenceForm()

    if request.method == "POST":
        if "hypothesis_statement" in request.form and hypothesis_form.validate():
            hypothesis = Hypothesis(
                statement=hypothesis_form.hypothesis_statement.data,
                analysis=analysis,
                author=current_user,
            )
            db.session.add(hypothesis)
            db.session.commit()

            log_action(
                user_id=current_user.id,
                action="create_hypothesis",
                target_type="Hypothesis",
                target_id=hypothesis.id,
                analysis_id=analysis.id,
                details=f"Added hypothesis to analysis '{analysis.title}'",
            )
            db.session.commit()

            flash("Hypothesis added successfully.", "success")
            return redirect(url_for("main.analysis_detail", analysis_id=analysis.id))

        if "evidence_statement" in request.form and evidence_form.validate():
            file_name, file_path = save_uploaded_file(evidence_form.evidence_file.data)

            evidence = Evidence(
                statement=evidence_form.evidence_statement.data,
                source=evidence_form.source.data,
                file_name=file_name,
                file_path=file_path,
                analysis=analysis,
                author=current_user,
            )
            db.session.add(evidence)
            db.session.commit()

            detail_text = f"Added evidence to analysis '{analysis.title}'"
            if file_name:
                detail_text += f" with attachment '{file_name}'"

            log_action(
                user_id=current_user.id,
                action="create_evidence",
                target_type="Evidence",
                target_id=evidence.id,
                analysis_id=analysis.id,
                details=detail_text,
            )
            db.session.commit()

            flash("Evidence added successfully.", "success")
            return redirect(url_for("main.analysis_detail", analysis_id=analysis.id))

    hypotheses, evidence_items, ratings_map, hypothesis_scores, audit_logs = build_analysis_context(
        analysis
    )

    return render_template(
        "analysis_detail.html",
        title=analysis.title,
        analysis=analysis,
        hypothesis_form=hypothesis_form,
        evidence_form=evidence_form,
        hypotheses=hypotheses,
        evidence_items=evidence_items,
        ratings_map=ratings_map,
        hypothesis_scores=hypothesis_scores,
        audit_logs=audit_logs,
    )


@main.route("/analysis/<int:analysis_id>/report")
@login_required
def analysis_report(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)
    hypotheses, evidence_items, ratings_map, hypothesis_scores, _audit_logs = build_analysis_context(
        analysis
    )

    return render_template(
        "analysis_report.html",
        title=f"Report - {analysis.title}",
        analysis=analysis,
        hypotheses=hypotheses,
        evidence_items=evidence_items,
        ratings_map=ratings_map,
        hypothesis_scores=hypothesis_scores,
    )


@main.route("/analysis/<int:analysis_id>/ai-summary")
@login_required
def analysis_ai_summary(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)

    hypotheses, evidence_items, ratings_map, hypothesis_scores, _audit_logs = build_analysis_context(
        analysis
    )
    ai_data = generate_ai_summary_data(analysis)

    log_action(
        user_id=current_user.id,
        action="generate_ai_summary",
        target_type="Analysis",
        target_id=analysis.id,
        analysis_id=analysis.id,
        details=f"Generated AI summary for analysis '{analysis.title}'",
    )
    db.session.commit()

    return render_template(
        "analysis_ai_summary.html",
        title=f"AI Summary - {analysis.title}",
        analysis=analysis,
        hypotheses=hypotheses,
        evidence_items=evidence_items,
        ratings_map=ratings_map,
        hypothesis_scores=hypothesis_scores,
        ai_data=ai_data,
    )


@main.route("/analysis/<int:analysis_id>/save-matrix", methods=["POST"])
@login_required
def save_matrix(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)

    valid_hypothesis_ids = {
        h.id for h in Hypothesis.query.filter_by(analysis_id=analysis.id).all()
    }
    valid_evidence_ids = {
        e.id for e in Evidence.query.filter_by(analysis_id=analysis.id).all()
    }

    created_count = 0
    updated_count = 0

    for key, raw_value in request.form.items():
        if not key.startswith("rating_"):
            continue

        try:
            _, evidence_id_str, hypothesis_id_str = key.split("_")
            evidence_id = int(evidence_id_str)
            hypothesis_id = int(hypothesis_id_str)
            value = int(raw_value)
        except (ValueError, IndexError):
            continue

        if value not in [-1, 0, 1]:
            continue

        if evidence_id not in valid_evidence_ids or hypothesis_id not in valid_hypothesis_ids:
            continue

        rating = Rating.query.filter_by(
            analysis_id=analysis.id,
            evidence_id=evidence_id,
            hypothesis_id=hypothesis_id,
        ).first()

        if rating:
            if rating.value != value:
                rating.value = value
                rating.user_id = current_user.id
                updated_count += 1

                log_action(
                    user_id=current_user.id,
                    action="update_rating",
                    target_type="Rating",
                    target_id=rating.id,
                    analysis_id=analysis.id,
                    details=f"Updated rating for Evidence {evidence_id} vs Hypothesis {hypothesis_id} to {value}",
                )
        else:
            new_rating = Rating(
                value=value,
                analysis_id=analysis.id,
                evidence_id=evidence_id,
                hypothesis_id=hypothesis_id,
                user_id=current_user.id,
            )
            db.session.add(new_rating)
            db.session.flush()
            created_count += 1

            log_action(
                user_id=current_user.id,
                action="create_rating",
                target_type="Rating",
                target_id=new_rating.id,
                analysis_id=analysis.id,
                details=f"Created rating for Evidence {evidence_id} vs Hypothesis {hypothesis_id} = {value}",
            )

    db.session.commit()

    if created_count == 0 and updated_count == 0:
        flash("No matrix changes were detected.", "info")
    else:
        flash(
            f"Matrix saved successfully. {created_count} new rating(s), {updated_count} updated rating(s).",
            "success",
        )

    return redirect(url_for("main.analysis_detail", analysis_id=analysis.id))


# -----------------------------
# Hypothesis edit/delete
# -----------------------------
@main.route("/hypothesis/<int:hypothesis_id>/edit", methods=["GET", "POST"])
@login_required
def edit_hypothesis(hypothesis_id):
    hypothesis = Hypothesis.query.get_or_404(hypothesis_id)
    form = HypothesisForm()

    if form.validate_on_submit():
        old_statement = hypothesis.statement
        hypothesis.statement = form.hypothesis_statement.data

        log_action(
            user_id=current_user.id,
            action="edit_hypothesis",
            target_type="Hypothesis",
            target_id=hypothesis.id,
            analysis_id=hypothesis.analysis_id,
            details=f"Changed hypothesis from '{old_statement[:80]}' to '{hypothesis.statement[:80]}'",
        )
        db.session.commit()

        flash("Hypothesis updated successfully.", "success")
        return redirect(url_for("main.analysis_detail", analysis_id=hypothesis.analysis_id))

    if request.method == "GET":
        form.hypothesis_statement.data = hypothesis.statement

    return render_template(
        "edit_hypothesis.html",
        title="Edit Hypothesis",
        form=form,
        hypothesis=hypothesis,
    )


@main.route("/hypothesis/<int:hypothesis_id>/delete", methods=["POST"])
@login_required
def delete_hypothesis(hypothesis_id):
    hypothesis = Hypothesis.query.get_or_404(hypothesis_id)
    analysis_id = hypothesis.analysis_id
    statement_preview = hypothesis.statement[:80]

    db.session.delete(hypothesis)

    log_action(
        user_id=current_user.id,
        action="delete_hypothesis",
        target_type="Hypothesis",
        target_id=hypothesis_id,
        analysis_id=analysis_id,
        details=f"Deleted hypothesis: '{statement_preview}'",
    )
    db.session.commit()

    flash("Hypothesis deleted successfully.", "info")
    return redirect(url_for("main.analysis_detail", analysis_id=analysis_id))


# -----------------------------
# Evidence edit/delete
# -----------------------------
@main.route("/evidence/<int:evidence_id>/edit", methods=["GET", "POST"])
@login_required
def edit_evidence(evidence_id):
    evidence = Evidence.query.get_or_404(evidence_id)
    form = EvidenceForm()

    if form.validate_on_submit():
        old_statement = evidence.statement
        old_source = evidence.source

        uploaded_file = form.evidence_file.data
        if uploaded_file and uploaded_file.filename:
            if evidence.file_path:
                delete_uploaded_file(evidence.file_path)
            file_name, file_path = save_uploaded_file(uploaded_file)
            evidence.file_name = file_name
            evidence.file_path = file_path

        evidence.statement = form.evidence_statement.data
        evidence.source = form.source.data

        log_action(
            user_id=current_user.id,
            action="edit_evidence",
            target_type="Evidence",
            target_id=evidence.id,
            analysis_id=evidence.analysis_id,
            details=f"Updated evidence. Old statement: '{old_statement[:80]}', old source: '{old_source or 'None'}'",
        )
        db.session.commit()

        flash("Evidence updated successfully.", "success")
        return redirect(url_for("main.analysis_detail", analysis_id=evidence.analysis_id))

    if request.method == "GET":
        form.evidence_statement.data = evidence.statement
        form.source.data = evidence.source

    return render_template(
        "edit_evidence.html",
        title="Edit Evidence",
        form=form,
        evidence=evidence,
    )


@main.route("/evidence/<int:evidence_id>/delete", methods=["POST"])
@login_required
def delete_evidence(evidence_id):
    evidence = Evidence.query.get_or_404(evidence_id)
    analysis_id = evidence.analysis_id
    statement_preview = evidence.statement[:80]

    if evidence.file_path:
        delete_uploaded_file(evidence.file_path)

    db.session.delete(evidence)

    log_action(
        user_id=current_user.id,
        action="delete_evidence",
        target_type="Evidence",
        target_id=evidence_id,
        analysis_id=analysis_id,
        details=f"Deleted evidence: '{statement_preview}'",
    )
    db.session.commit()

    flash("Evidence deleted successfully.", "info")
    return redirect(url_for("main.analysis_detail", analysis_id=analysis_id))