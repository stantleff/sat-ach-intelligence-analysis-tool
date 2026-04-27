# SAT/ACH Intelligence Analysis Tool

A full-stack web application designed to support structured intelligence analysis using the Analysis of Competing Hypotheses (ACH) method. The system allows analysts to create shared analysis topics, add competing hypotheses, upload evidence, evaluate evidence against hypotheses, generate scoring summaries, review audit logs, and produce an AI-style analytic summary.

This project was built as a capstone system to demonstrate information systems design, relational database modeling, secure user workflows, decision support, and structured analytic reasoning.

---

## Project Overview

The SAT/ACH Intelligence Analysis Tool helps users organize intelligence-style analysis in a structured way. Instead of allowing conclusions to be formed informally, the system guides users through a repeatable process:

1. Create an analytic topic.
2. Add competing hypotheses.
3. Add supporting or contradicting evidence.
4. Score each evidence item against each hypothesis.
5. Review ranked hypothesis results.
6. Generate a structured analytic summary.
7. Review audit activity for accountability.

The goal of the system is to reduce bias, improve traceability, and support more defensible analytic conclusions.

---

## Key Features

- User registration and login
- Shared public analysis topics
- Competing hypothesis creation
- Evidence submission with optional file uploads
- Image and document evidence support
- ACH rating matrix using `-1`, `0`, and `1`
- Single-button matrix save
- Automatic hypothesis scoring and ranking
- AI-style local analytic summary generator
- Printable report view
- Edit and delete functionality
- Audit logging for major user actions
- Professional dashboard-style user interface

---

## Screenshots

### Home Dashboard

![Home Dashboard](docs/screenshots/home-dashboard.png)

### Analysis Workspace

![Analysis Workspace](docs/screenshots/analysis-workspace.png)

### Hypotheses and Evidence

![Hypotheses and Evidence](docs/screenshots/hypotheses-evidence.png)

![Hypotheses and Evidence](docs/screenshots/hypotheses-evidence1.png)

### ACH Rating Matrix

![ACH Rating Matrix](docs/screenshots/ach-matrix.png)

### AI Agent Summary

![AI Agent Summary](docs/screenshots/ai-summary.png)

![AI Agent Summary](docs/screenshots/ai-summary1.png)

### Audit Log

![Audit Log](docs/screenshots/audit-log.png)

### Report View

![Report View](docs/screenshots/report-view.png)

![Report View](docs/screenshots/report-view1.png)

---

## Tech Stack

### Backend
- Python
- Flask
- Flask-SQLAlchemy
- Flask-Login
- Flask-Bcrypt
- Flask-WTF

### Frontend
- HTML
- CSS
- Bootstrap
- Jinja templates

### Database
- SQLite for local development
- SQLAlchemy ORM for relational database modeling

### Other Tools
- Git and GitHub
- VS Code / PyCharm
- DB Browser for SQLite or SQLite Viewer

---

## Database Design

The application uses a relational database structure implemented with SQLAlchemy ORM.

Main tables include:

- `User`
- `Analysis`
- `Hypothesis`
- `Evidence`
- `Rating`
- `AuditLog`

The most important relational feature is the `Rating` table. It connects evidence items to hypotheses and stores the ACH score for each relationship.

Example relationship:

```text
Evidence Item + Hypothesis = Rating Value
