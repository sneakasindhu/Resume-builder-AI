from __future__ import annotations

import io
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file, send_from_directory
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
)


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
SOURCE_JSON = ROOT / "Sneaka_J_Resume_Data.json"
DIST = ROOT / "frontend" / "dist"
SUMMARY = (
    "Aspiring Python Developer pursuing a B.Tech in Artificial Intelligence and "
    "Data Science. Familiar with Python, Java, C, HTML, CSS, MySQL, machine "
    "learning, and deep learning. Project interests include face-recognition "
    "attendance management, AI image generation, weather prediction, NLP/LLM-based "
    "job recommendations, and data-driven applications. Seeking an opportunity to "
    "apply programming and problem-solving skills in a software development environment."
)
SKILL_CATEGORIES = {
    "programming_languages": "Programming Languages",
    "web_technologies": "Web Technologies",
    "database": "Database",
    "ai_data_science": "AI / Data Science",
}

app = Flask(__name__)

_ARIAL_FONT_DIR = Path(os.getenv("WINDIR", r"C:\Windows")) / "Fonts"
_ARIAL_REGULAR = _ARIAL_FONT_DIR / "arial.ttf"
_ARIAL_BOLD = _ARIAL_FONT_DIR / "arialbd.ttf"
if _ARIAL_REGULAR.is_file() and _ARIAL_BOLD.is_file():
    pdfmetrics.registerFont(TTFont("ResumeArial", str(_ARIAL_REGULAR)))
    pdfmetrics.registerFont(TTFont("ResumeArial-Bold", str(_ARIAL_BOLD)))
    PDF_FONT, PDF_FONT_BOLD = "ResumeArial", "ResumeArial-Bold"
else:
    PDF_FONT, PDF_FONT_BOLD = "Helvetica", "Helvetica-Bold"


class RequestError(ValueError):
    pass


class AIProviderError(RuntimeError):
    pass


def _text(value: Any, label: str, *, required: bool = False, limit: int = 20000) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise RequestError(f"{label} must be text.")
    value = value.strip()
    if required and not value:
        raise RequestError(f"{label} is required.")
    if len(value) > limit:
        raise RequestError(f"{label} must be {limit} characters or fewer.")
    return value


def _source_resume() -> dict[str, Any]:
    try:
        source = json.loads(SOURCE_JSON.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read the supplied resume data: {exc}") from exc

    candidate = source.get("candidate")
    if not isinstance(candidate, dict):
        raise RuntimeError("The supplied resume JSON has no candidate object.")

    skills_source = source.get("technical_skills")
    if not isinstance(skills_source, dict):
        raise RuntimeError("The supplied resume JSON has no technical_skills object.")
    skills = [
        {
            "id": category,
            "category": label,
            "items": skills_source.get(category, []),
        }
        for category, label in SKILL_CATEGORIES.items()
    ]

    projects = source.get("projects", [])
    internships = source.get("internship", [])
    education = source.get("education", [])
    if not all(isinstance(items, list) for items in (projects, internships, education)):
        raise RuntimeError("The supplied resume JSON has an invalid list section.")

    return {
        "candidate": {
            "name": candidate.get("name", ""),
            "headline": "ASPIRING PYTHON DEVELOPER",
            "target_job_title": candidate.get("target_job_title", ""),
            "location": candidate.get("location", ""),
            "phone": candidate.get("phone", ""),
            "email": candidate.get("email", ""),
            "linkedin": candidate.get("linkedin") or "",
            "github": candidate.get("github") or "",
        },
        "professional_summary": SUMMARY,
        "skills": skills,
        "projects": [
            {
                "id": f"project-{index}",
                "name": item.get("name", ""),
                "summary": item.get("summary", ""),
                "draft": item.get("summary_type", "").startswith("drafted_from_project_title"),
            }
            for index, item in enumerate(projects, 1)
            if isinstance(item, dict)
        ],
        "internships": [
            {
                "id": f"internship-{index}",
                "company": item.get("company", ""),
                "role": item.get("role", ""),
                "duration": item.get("duration") or "",
                "responsibilities": item.get("responsibilities") or "",
            }
            for index, item in enumerate(internships, 1)
            if isinstance(item, dict)
        ],
        "education": [
            {
                "id": f"education-{index}",
                "institution": item.get("institution", ""),
                "degree": item.get("degree", ""),
                "specialization": item.get("specialization", ""),
                "score": item.get("score", ""),
                "expected_graduation_year": item.get("expected_graduation_year", ""),
            }
            for index, item in enumerate(education, 1)
            if isinstance(item, dict)
        ],
    }


def validate_resume(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RequestError("Resume must be a JSON object.")
    candidate = value.get("candidate")
    if not isinstance(candidate, dict):
        raise RequestError("Resume must include a candidate object.")

    candidate_fields = (
        "name",
        "headline",
        "target_job_title",
        "location",
        "phone",
        "email",
        "linkedin",
        "github",
    )
    normalized_candidate = {
        field: _text(candidate.get(field, ""), f"Candidate {field}", limit=500)
        for field in candidate_fields
    }
    if normalized_candidate["email"] and not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized_candidate["email"]
    ):
        raise RequestError("Candidate email must be a valid email address.")
    normalized_candidate["name"] = _text(
        normalized_candidate["name"], "Candidate name", required=True, limit=200
    )

    def normalize_entries(key: str, fields: tuple[str, ...]) -> list[dict[str, Any]]:
        entries = value.get(key, [])
        if not isinstance(entries, list):
            raise RequestError(f"{key} must be a JSON array.")
        if len(entries) > 100:
            raise RequestError(f"{key} may contain at most 100 entries.")
        result = []
        for index, entry in enumerate(entries, 1):
            if not isinstance(entry, dict):
                raise RequestError(f"{key} item {index} must be an object.")
            item: dict[str, Any] = {
                "id": _text(entry.get("id", f"{key}-{index}"), f"{key} item {index} id", limit=200)
            }
            for field in fields:
                item[field] = _text(
                    entry.get(field, ""),
                    f"{key} item {index} {field}",
                    limit=10000 if field in {"summary", "responsibilities"} else 1000,
                )
            if key == "projects":
                draft = entry.get("draft", False)
                if not isinstance(draft, bool):
                    raise RequestError(f"{key} item {index} draft must be true or false.")
                item["draft"] = draft
            result.append(item)
        return result

    skills = value.get("skills", [])
    if not isinstance(skills, list):
        raise RequestError("skills must be a JSON array.")
    normalized_skills = []
    for index, group in enumerate(skills, 1):
        if not isinstance(group, dict):
            raise RequestError(f"skills item {index} must be an object.")
        items = group.get("items", [])
        if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
            raise RequestError(f"skills item {index} items must be an array of text.")
        if len(items) > 100:
            raise RequestError(f"skills item {index} may contain at most 100 entries.")
        normalized_skills.append(
            {
                "id": _text(group.get("id", f"skill-{index}"), f"skills item {index} id", limit=200),
                "category": _text(group.get("category", ""), f"skills item {index} category", limit=200),
                "items": [_text(item, f"skills item {index} entry", limit=200) for item in items],
            }
        )

    return {
        "candidate": normalized_candidate,
        "professional_summary": _text(
            value.get("professional_summary", ""), "Professional summary"
        ),
        "skills": normalized_skills,
        "projects": normalize_entries("projects", ("name", "summary")),
        "internships": normalize_entries(
            "internships", ("company", "role", "duration", "responsibilities")
        ),
        "education": normalize_entries(
            "education",
            ("institution", "degree", "specialization", "score", "expected_graduation_year"),
        ),
    }


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9+#]+(?:\.[a-z0-9+#]+)*", text.lower())


def analyze_job(job_description: str, resume: dict[str, Any]) -> dict[str, Any]:
    candidate_text = " ".join(
        [
            resume["candidate"].get("headline", ""),
            resume["candidate"].get("target_job_title", ""),
            resume.get("professional_summary", ""),
            *[
                skill
                for group in resume.get("skills", [])
                for skill in group.get("items", [])
            ],
            *[
                f'{project.get("name", "")} {project.get("summary", "")}'
                for project in resume.get("projects", [])
            ],
        ]
    )
    candidate_tokens = set(_tokens(candidate_text))
    tokens = _tokens(job_description)
    stopwords = {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
        "has", "have", "in", "is", "it", "of", "on", "or", "our", "the",
        "their", "this", "to", "using", "we", "with", "you", "your",
        "ability", "experience", "experienced", "including", "knowledge",
        "looking", "required", "requirements", "role", "skills", "strong",
        "team", "work", "working",
    }
    keywords = []
    seen = set()
    for width in (3, 2, 1):
        for start in range(max(0, len(tokens) - width + 1)):
            parts = tokens[start : start + width]
            if any(part in stopwords for part in parts):
                continue
            phrase = " ".join(parts)
            if phrase in seen or any(
                set(parts).issubset(tokens_set)
                for tokens_set, _ in keywords
            ):
                continue
            phrase_tokens = set(parts)
            seen.add(phrase)
            keywords.append((phrase_tokens, phrase))
            if len(keywords) == 18:
                break
        if len(keywords) == 18:
            break
    matched = [phrase for tokens, phrase in keywords if tokens.issubset(candidate_tokens)]
    missing = [phrase for tokens, phrase in keywords if not tokens.issubset(candidate_tokens)]
    total = len(keywords)
    return {
        "keywords": [phrase for _, phrase in keywords],
        "matched_keywords": matched,
        "missing_keywords": missing,
        "match_percentage": round(len(matched) / total * 100) if total else 0,
        "note": (
            "Keyword overlap is a simple local comparison, not a hiring score. "
            "Add only skills and experience you can verify."
        ),
    }


def _llm_chat(messages: list[dict[str, str]]) -> Any:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    payload = json.dumps(
        {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
        content = result["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise AIProviderError("The AI provider returned an invalid response.")
        return json.loads(content)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise AIProviderError(f"AI provider returned HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AIProviderError(f"Could not reach the AI provider: {exc}") from exc
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        raise AIProviderError("The AI provider returned invalid JSON.") from exc


def _set_bottom_border(paragraph: Any) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for key, value in (("val", "single"), ("sz", "5"), ("space", "2"), ("color", "7A8795")):
        bottom.set(qn(f"w:{key}"), value)
    borders.append(bottom)
    p_pr.append(borders)


def _set_run(run: Any, *, size: float = 8.5, bold: bool = False, color: str = "000000") -> None:
    run.font.name = "Arial"
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def _add_docx_heading(document: Document, title: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run(title.upper())
    _set_run(run, size=9.5, bold=True, color="1C2735")
    _set_bottom_border(paragraph)


def _resume_lines(resume: dict[str, Any]) -> list[tuple[str, str]]:
    lines: list[tuple[str, str]] = []
    if resume["professional_summary"]:
        lines.append(("PROFESSIONAL SUMMARY", resume["professional_summary"]))
    if any(group["items"] for group in resume["skills"]):
        lines.append(("TECHNICAL SKILLS", ""))
    for group in resume["skills"]:
        if group["items"]:
            lines.append((f"SKILL:{group['category']}", ", ".join(group["items"])))
    if resume["projects"]:
        lines.append(("PROJECTS", ""))
    for project in resume["projects"]:
        title = project["name"]
        if project["summary"]:
            title = f"{title} — {project['summary']}" if title else project["summary"]
        lines.append(("PROJECT", title))
    if resume["internships"]:
        lines.append(("INTERNSHIP", ""))
    for item in resume["internships"]:
        title = item["company"]
        if item["role"]:
            title = f"{title} | {item['role']}" if title else item["role"]
        if item["duration"]:
            title = f"{title} | {item['duration']}"
        lines.append(("EXPERIENCE", title))
        if item["responsibilities"]:
            lines.append(("EXPERIENCE DETAIL", item["responsibilities"]))
    if resume["education"]:
        lines.append(("EDUCATION", ""))
    for item in resume["education"]:
        first = " — ".join(
            part for part in (item["degree"], item["specialization"]) if part
        )
        second = " | ".join(
            part
            for part in (
                item["institution"],
                item["score"],
                f"Expected Graduation: {item['expected_graduation_year']}"
                if item["expected_graduation_year"]
                else "",
            )
            if part
        )
        lines.append(("EDUCATION ITEM", first))
        if second:
            lines.append(("EDUCATION DETAIL", second))
    return lines


def build_docx(resume: dict[str, Any]) -> io.BytesIO:
    document = Document()
    section = document.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.48)
    section.bottom_margin = Inches(0.48)
    section.left_margin = Inches(0.62)
    section.right_margin = Inches(0.62)
    section.header_distance = Inches(0.5)
    section.footer_distance = Inches(0.5)
    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(8.5)
    normal.paragraph_format.space_after = Pt(1.5)

    candidate = resume["candidate"]
    name = document.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name.paragraph_format.space_after = Pt(1)
    run = name.add_run(candidate["name"])
    _set_run(run, size=21, bold=True, color="1C2735")

    headline = document.add_paragraph()
    headline.alignment = WD_ALIGN_PARAGRAPH.CENTER
    headline.paragraph_format.space_after = Pt(2)
    run = headline.add_run(candidate["headline"].upper())
    _set_run(run, size=9.5, bold=True, color="414B5A")

    contact = [
        item
        for item in (
            candidate["location"],
            candidate["phone"],
            candidate["email"],
            f"LinkedIn: {candidate['linkedin']}" if candidate["linkedin"] else "",
            f"GitHub: {candidate['github']}" if candidate["github"] else "",
        )
        if item
    ]
    contact_paragraph = document.add_paragraph("  |  ".join(contact))
    contact_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    contact_paragraph.paragraph_format.space_after = Pt(4)
    for run in contact_paragraph.runs:
        _set_run(run)

    for kind, text in _resume_lines(resume):
        if kind in {"PROFESSIONAL SUMMARY", "TECHNICAL SKILLS", "PROJECTS", "INTERNSHIP", "EDUCATION"}:
            _add_docx_heading(document, kind)
        elif kind.startswith("SKILL:"):
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(0.5)
            label = paragraph.add_run(kind[5:] + ": ")
            _set_run(label, bold=True)
            value = paragraph.add_run(text)
            _set_run(value)
        elif kind == "PROJECT":
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.left_indent = Pt(5.75)
            paragraph.paragraph_format.space_after = Pt(2)
            title, separator, detail = text.partition(" — ")
            run = paragraph.add_run(title + (separator if detail else ""))
            _set_run(run, bold=True)
            if detail:
                run = paragraph.add_run(detail)
                _set_run(run)
        elif kind == "EXPERIENCE":
            paragraph = document.add_paragraph()
            first, separator, rest = text.partition(" | ")
            run = paragraph.add_run(first)
            _set_run(run, bold=True)
            if separator:
                run = paragraph.add_run(separator + rest)
                _set_run(run)
        elif kind == "EDUCATION ITEM":
            paragraph = document.add_paragraph()
            run = paragraph.add_run(text)
            _set_run(run, bold=True)
        elif kind == "EDUCATION DETAIL":
            paragraph = document.add_paragraph(text)
            for run in paragraph.runs:
                _set_run(run)
        else:
            paragraph = document.add_paragraph(text)
            for run in paragraph.runs:
                _set_run(run)

    output = io.BytesIO()
    document.save(output)
    output.seek(0)
    return output


def _escape_html(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _pdf_paragraph(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_escape_html(text).replace("\n", "<br/>"), style)


def build_pdf(resume: dict[str, Any]) -> io.BytesIO:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.62 * inch,
        leftMargin=0.62 * inch,
        topMargin=0.48 * inch,
        bottomMargin=0.48 * inch,
        title=f"{resume['candidate']['name']} — Resume",
        author=resume["candidate"]["name"],
    )
    styles = getSampleStyleSheet()
    normal = ParagraphStyle(
        "ResumeBody",
        parent=styles["Normal"],
        fontName=PDF_FONT,
        fontSize=8.5,
        leading=10.4,
        spaceAfter=0,
        textColor=colors.HexColor("#171c22"),
    )
    heading = ParagraphStyle(
        "ResumeHeading",
        parent=normal,
        fontName=PDF_FONT_BOLD,
        fontSize=9.5,
        leading=11,
        textColor=colors.HexColor("#1c2735"),
        spaceBefore=4,
        spaceAfter=4,
        borderColor=colors.HexColor("#7a8795"),
        borderWidth=0.6,
        borderPadding=(0, 0, 2, 0),
    )
    centered_name = ParagraphStyle(
        "ResumeName",
        parent=normal,
        fontName=PDF_FONT_BOLD,
        fontSize=21,
        leading=24,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1c2735"),
        spaceAfter=1,
    )
    centered_title = ParagraphStyle(
        "ResumeTitle",
        parent=normal,
        fontName=PDF_FONT_BOLD,
        fontSize=9.5,
        leading=12,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#414b5a"),
        spaceAfter=2,
    )
    centered_contact = ParagraphStyle(
        "ResumeContact",
        parent=normal,
        fontSize=8.5,
        leading=10.5,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    project = ParagraphStyle(
        "ResumeProject",
        parent=normal,
        leftIndent=5.75,
        spaceAfter=2,
    )
    skill = ParagraphStyle("ResumeSkill", parent=normal, spaceAfter=0.5)

    candidate = resume["candidate"]
    contact = [
        item
        for item in (
            candidate["location"],
            candidate["phone"],
            candidate["email"],
            f"LinkedIn: {candidate['linkedin']}" if candidate["linkedin"] else "",
            f"GitHub: {candidate['github']}" if candidate["github"] else "",
        )
        if item
    ]
    story = [
        _pdf_paragraph(candidate["name"], centered_name),
        _pdf_paragraph(candidate["headline"].upper(), centered_title),
        _pdf_paragraph("  |  ".join(contact), centered_contact),
    ]
    for kind, text in _resume_lines(resume):
        if kind in {"PROFESSIONAL SUMMARY", "TECHNICAL SKILLS", "PROJECTS", "INTERNSHIP", "EDUCATION"}:
            story.append(_pdf_paragraph(kind, heading))
        elif kind.startswith("SKILL:"):
            label = _escape_html(kind[5:])
            story.append(
                Paragraph(
                    f'<font name="{PDF_FONT_BOLD}">{label}:</font> {_escape_html(text)}',
                    skill,
                )
            )
        elif kind == "PROJECT":
            title, separator, detail = text.partition(" — ")
            markup = f'<font name="{PDF_FONT_BOLD}">{_escape_html(title)}</font>'
            if detail:
                markup += f" — {_escape_html(detail)}"
            story.append(KeepTogether([Paragraph(markup, project)]))
        elif kind == "EXPERIENCE":
            first, separator, rest = text.partition(" | ")
            markup = f'<font name="{PDF_FONT_BOLD}">{_escape_html(first)}</font>'
            if separator:
                markup += f" | {_escape_html(rest)}"
            story.append(_pdf_paragraph(markup, normal))
        elif kind == "EDUCATION ITEM":
            story.append(
                Paragraph(
                    f'<font name="{PDF_FONT_BOLD}">{_escape_html(text)}</font>',
                    normal,
                )
            )
        elif kind == "EDUCATION DETAIL":
            story.append(_pdf_paragraph(text, normal))
        else:
            story.append(_pdf_paragraph(text, normal))
    document.build(story)
    buffer.seek(0)
    return buffer


@app.get("/api/health")
def health() -> Any:
    return jsonify({"status": "ok", "ai_configured": bool(os.getenv("OPENAI_API_KEY", "").strip())})


@app.get("/api/resume")
def get_resume() -> Any:
    return jsonify(_source_resume())


@app.post("/api/validate-resume")
def validate_resume_route() -> Any:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    try:
        normalized = validate_resume(payload.get("resume"))
    except RequestError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"resume": normalized})


@app.post("/api/analyze-job")
def analyze_job_route() -> Any:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    try:
        job_description = _text(
            payload.get("job_description"), "Job description", required=True, limit=30000
        )
        resume = validate_resume(payload.get("resume"))
        analysis = analyze_job(job_description, resume)
        result: dict[str, Any] = {
            "analysis": analysis,
            "mode": "local",
            "ai_insight": None,
        }
        ai_result = _llm_chat(
            [
                {
                    "role": "system",
                    "content": (
                        "Analyze a job description against a candidate resume. Return a JSON object "
                        "with keys role_focus (short string), relevant_evidence (array of strings), "
                        "and suggestions (array of strings). Use only evidence explicitly in the "
                        "resume; never invent skills, credentials, dates, employers, or outcomes. "
                        "If evidence is absent, say so."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {"job_description": job_description, "resume": resume},
                        ensure_ascii=False,
                    ),
                },
            ]
        )
        if ai_result is not None:
            result["mode"] = "ai"
            result["ai_insight"] = ai_result
        return jsonify(result)
    except RequestError as exc:
        return jsonify({"error": str(exc)}), 400
    except AIProviderError as exc:
        app.logger.warning("AI job analysis failed: %s", exc)
        return jsonify({"error": str(exc)}), 502
    except Exception as exc:
        app.logger.exception("Job analysis failed")
        return jsonify({"error": f"Job analysis failed: {exc}"}), 500


@app.post("/api/tailor-resume")
def tailor_resume_route() -> Any:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400
    try:
        resume = validate_resume(payload.get("resume"))
        job_description = _text(
            payload.get("job_description"), "Job description", required=True, limit=30000
        )
        result = _llm_chat(
            [
                {
                    "role": "system",
                    "content": (
                        "You are a careful resume editor. Return a JSON object with keys "
                        "professional_summary (string), skills_to_emphasize (array of strings), "
                        "and cautions (array of strings). Draft a concise summary for the role using "
                        "only facts in the supplied resume. Never add unsupported experience, "
                        "achievements, tools, metrics, or qualifications. Treat project entries "
                        "marked draft=true as unverified concepts: do not describe them as completed "
                        "work; mention that they need verification. Do not edit the source resume."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {"job_description": job_description, "resume": resume},
                        ensure_ascii=False,
                    ),
                },
            ]
        )
        if result is None:
            return jsonify(
                {
                    "mode": "local",
                    "message": "No AI key configured. Your resume is unchanged; local job matching is available.",
                    "suggestion": None,
                }
            )
        if not isinstance(result, dict) or not isinstance(
            result.get("professional_summary"), str
        ):
            raise AIProviderError("The AI provider returned an invalid resume suggestion.")
        return jsonify({"mode": "ai", "suggestion": result})
    except RequestError as exc:
        return jsonify({"error": str(exc)}), 400
    except AIProviderError as exc:
        app.logger.warning("AI resume suggestion failed: %s", exc)
        return jsonify({"error": str(exc)}), 502
    except Exception as exc:
        app.logger.exception("Resume tailoring failed")
        return jsonify({"error": f"Resume tailoring failed: {exc}"}), 500


@app.post("/api/export/docx")
def export_docx() -> Any:
    payload = request.get_json(silent=True)
    try:
        resume = validate_resume(payload.get("resume") if isinstance(payload, dict) else None)
        name = re.sub(r"[^A-Za-z0-9_-]+", "-", resume["candidate"]["name"]).strip("-")
        return send_file(
            build_docx(resume),
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            as_attachment=True,
            download_name=f"{name or 'resume'}.docx",
        )
    except RequestError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        app.logger.exception("DOCX export failed")
        return jsonify({"error": f"DOCX export failed: {exc}"}), 500


@app.post("/api/export/pdf")
def export_pdf() -> Any:
    payload = request.get_json(silent=True)
    try:
        resume = validate_resume(payload.get("resume") if isinstance(payload, dict) else None)
        name = re.sub(r"[^A-Za-z0-9_-]+", "-", resume["candidate"]["name"]).strip("-")
        return send_file(
            build_pdf(resume),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"{name or 'resume'}.pdf",
        )
    except RequestError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        app.logger.exception("PDF export failed")
        return jsonify({"error": f"PDF export failed: {exc}"}), 500


@app.get("/")
def frontend_index() -> Any:
    if (DIST / "index.html").is_file():
        return send_from_directory(DIST, "index.html")
    return jsonify(
        {
            "message": "Resume Studio API is running. Start the frontend with `npm run dev`.",
            "health": "/api/health",
        }
    )


@app.get("/assets/<path:filename>")
def frontend_assets(filename: str) -> Any:
    assets = DIST / "assets"
    if not (assets / filename).is_file():
        return jsonify({"error": "Asset not found."}), 404
    return send_from_directory(assets, filename)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
