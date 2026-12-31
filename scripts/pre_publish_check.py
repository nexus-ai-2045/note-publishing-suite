#!/usr/bin/env python3
"""Run local pre-publication checks for a Note draft."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

_LOADER_SPEC = importlib.util.spec_from_file_location(
    "_nps_loader_bootstrap", Path(__file__).with_name("nps_script_loader.py"))
if _LOADER_SPEC is None or _LOADER_SPEC.loader is None:
    raise ImportError("cannot load NPS script loader")
_LOADER_MODULE = importlib.util.module_from_spec(_LOADER_SPEC)
_LOADER_SPEC.loader.exec_module(_LOADER_MODULE)
_load_sibling_module = _LOADER_MODULE.load_script

evaluate = _load_sibling_module("note_authorship_gate").evaluate
frontmatter_fields = _load_sibling_module("note_authorship_gate").frontmatter_fields
read_workspace_settings = _load_sibling_module("note_workflow_gate").read_workspace_settings


SECRET_PATTERNS = [
    # musk-says-… のような、単語の途中の sk- から続く題名URLだけを外す。
    # 外す区切りは、英小文字15字まで、数字4字まで、英小文字の前か後ろに数字4字まで（039high）。
    # 単独の sk- と、大文字・下線・長い続き・UUIDのように英数字が混ざる値は、単語に付いていても止める。
    re.compile(
        r"(?!(?<=[a-z])sk-(?:[0-9]{0,4}[a-z]{1,15}|[a-z]{1,15}[0-9]{1,4}|[0-9]{1,4})"
        r"(?:-(?:[0-9]{0,4}[a-z]{1,15}|[a-z]{1,15}[0-9]{1,4}|[0-9]{1,4})){1,40}(?![A-Za-z0-9_-]))"
        r"sk-[A-Za-z0-9_-]{20,}",
    ),
    re.compile(r"ghp_[A-Za-z0-9_]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]

WARNING_PATTERNS = {
    "html_comment": re.compile(r"<!--.*?-->", re.S),
    "todo_marker": re.compile(r"\b(TODO|FIXME)\b", re.I),
    "uncertain_japanese": re.compile(r"(未確認|要確認|仮置き|あとで|TODO|内部メモ)"),
    "private_url_hint": re.compile('(localhost|127\\.0\\.0\\.1|file://|C:\\\\\\\\{users}|/{users}/)'.format(users=re.escape("Users"))),
}

PUBLICATION_DATE_KEYS = {
    "publish_at",
    "publish_date",
    "published_at",
    "publication_at",
    "publication_date",
    "scheduled_at",
    "scheduled_publish_at",
    "target_publish_at",
}

ISO_DATE_PATTERN = re.compile(r"\b(20\d{2})-(0[1-9]|1[0-2])-([0-2]\d|3[01])\b")
JAPANESE_DATE_PATTERN = re.compile(r"\b(20\d{2})年(1[0-2]|0?[1-9])月(3[01]|[12]\d|0?[1-9])日")
RECHECK_REQUIRED_PATTERN = re.compile(
    r"(公開時|公開時点|記事公開時|公開前|投稿時|投稿時点).{0,16}(再確認|要確認)"
    r"|(?:再確認|要確認).{0,16}(公開時|公開時点|記事公開時|公開前|投稿時|投稿時点)"
)


EDITORIAL_REVIEW_SCHEMA = "nps-prepublish-review/v1"


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _reject_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate receipt key: {key}")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> Any:
    raise ValueError(f"invalid JSON constant: {value}")


def load_editorial_review_receipt(path: Path) -> dict[str, Any]:
    """Load a strict receipt; JSON files are data, not authenticity proof."""
    receipt = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=_reject_duplicate_pairs,
        parse_constant=_reject_json_constant,
    )
    if not isinstance(receipt, dict):
        raise ValueError("editorial review receipt must be an object")
    return receipt


def validate_pre_publish_review_receipt(
    receipt: dict[str, Any],
    text: str,
    *,
    article_id: str | None,
    conversation_id: str | None,
) -> list[str]:
    """Validate binding; trusted runtime remains responsible for authenticity."""
    errors: list[str] = []
    if not isinstance(article_id, str) or not article_id.strip():
        errors.append("article_id is missing")
    if not isinstance(conversation_id, str) or not conversation_id.strip():
        errors.append("conversation_id is missing")
    if receipt.get("schema_version") != EDITORIAL_REVIEW_SCHEMA:
        errors.append("schema_version is invalid")
    for key, expected in (
        ("article_id", article_id),
        ("conversation_id", conversation_id),
        ("status", "review_required"),
        ("actor", "user"),
        ("draft_sha256", _sha256(text.encode("utf-8"))),
    ):
        if receipt.get(key) != expected:
            errors.append(f"{key} does not match current review target")
    _, body = split_frontmatter(text)
    if receipt.get("body_sha256") != _sha256(body.encode("utf-8")):
        errors.append("body_sha256 does not match current review target")
    if receipt.get("issue_codes") != ["missing_early_takeaway"]:
        errors.append("issue_codes must contain only missing_early_takeaway")
    for key in ("reason", "evidence_ref"):
        if not isinstance(receipt.get(key), str) or not receipt[key].strip():
            errors.append(f"{key} is missing")
    try:
        observed_at = datetime.fromisoformat(receipt.get("observed_at"))
        if observed_at.utcoffset() is None:
            errors.append("observed_at must include timezone")
    except (TypeError, ValueError):
        errors.append("observed_at is invalid")
    return errors


def apply_editorial_review(
    issues: list[dict[str, Any]],
    receipt_path: Path | None,
    text: str,
    *,
    article_id: str | None,
    conversation_id: str | None,
) -> list[dict[str, Any]]:
    """Classify one explicitly reviewed editorial issue without clearing errors."""
    if receipt_path is None:
        return issues
    try:
        receipt = load_editorial_review_receipt(receipt_path)
        errors = validate_pre_publish_review_receipt(
            receipt, text, article_id=article_id, conversation_id=conversation_id
        )
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        errors = [str(exc)]
    if errors:
        issues.append({
            "severity": "error",
            "code": "invalid_editorial_review_receipt",
            "message": "; ".join(errors),
        })
        return issues
    for issue in issues:
        if issue.get("code") == "missing_early_takeaway":
            issue["severity"] = "review_required"
    return issues


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text

    metadata = frontmatter_fields(text)
    metadata["__raw_frontmatter"] = text[4:end]
    return metadata, text[end + len("\n---") :]


def parse_date(value: str) -> date | None:
    match = ISO_DATE_PATTERN.search(value)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None

    match = JAPANESE_DATE_PATTERN.search(value)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    return None


def publication_date_from_metadata(metadata: dict[str, str]) -> date | None:
    for key in PUBLICATION_DATE_KEYS:
        value = metadata.get(key)
        if not value:
            continue
        parsed = parse_date(value)
        if parsed:
            return parsed
    return None


def find_future_date_issues(body: str, publication_date: date | None) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if not publication_date:
        return issues

    seen: set[tuple[int, str]] = set()
    for line_no, line in enumerate(body.splitlines(), 1):
        for pattern in (ISO_DATE_PATTERN, JAPANESE_DATE_PATTERN):
            for match in pattern.finditer(line):
                parsed = parse_date(match.group(0))
                if not parsed or parsed <= publication_date:
                    continue
                key = (line_no, match.group(0))
                if key in seen:
                    continue
                seen.add(key)
                issues.append(
                    {
                        "severity": "warning",
                        "code": "future_dated_claim",
                        "message": (
                            f"date {match.group(0)} is after publication date "
                            f"{publication_date.isoformat()}"
                        ),
                        "line": line_no,
                        "date": match.group(0),
                        "publication_date": publication_date.isoformat(),
                        "snippet": line.strip()[:180],
                    }
                )
    return issues


def find_recheck_issues(body: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for line_no, line in enumerate(body.splitlines(), 1):
        if not RECHECK_REQUIRED_PATTERN.search(line):
            continue
        issues.append(
            {
                "severity": "warning",
                "code": "publish_time_recheck_required",
                "message": "publication-time recheck marker found",
                "line": line_no,
                "snippet": line.strip()[:180],
            }
        )
    return issues


def _collect_content_issues(text: str) -> list[dict[str, Any]]:
    """入力表現に依存しない秘密情報・作業残骸の検査。"""
    issues: list[dict[str, Any]] = []
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            issues.append({"severity": "error", "code": "secret_like_value", "message": "secret-like value found"})
    for code, pattern in WARNING_PATTERNS.items():
        if pattern.search(text):
            issues.append({"severity": "warning", "code": code, "message": f"{code} found"})
    return issues


def collect_published_issues(text: str) -> list[dict[str, Any]]:
    """公開観測のplain textを検査。題名・見出し・導入の制作判定は行わない。"""
    issues = _collect_content_issues(text)
    if "内部メモ" in text:
        issues.append({"severity": "error", "code": "internal_memo",
                       "message": "公開本文に内部メモの表示が残っています"})
    issues.extend(find_recheck_issues(text))
    return issues


def _has_early_summary_section(intro: str) -> bool:
    """Recognize a summary heading only with prose inside the early window."""
    in_summary = False
    # Reuse the existing stdlib Markdown visibility helper: fenced/inline code
    # and link destinations must not supply reader-facing summary content.
    visible = re.sub(r"<!--.*?(?:-->|\Z)", "", intro, flags=re.S)
    # The caller already removed frontmatter. A leading blank prevents a body
    # horizontal rule from being parsed as a new frontmatter opener.
    rendered = {row - 1: text for row, text in
                _load_sibling_module("note_author_vocabulary").visible_lines(("\n" + visible).encode("utf-8")).items()}
    for row, line in enumerate(visible.splitlines(), 1):
        if row not in rendered or line.expandtabs(4).startswith("    "):
            continue
        heading = re.match(r"^ {0,3}#{1,6}[ \t]+(.+?)\s*#*\s*$", line)
        if heading:
            in_summary = bool(re.fullmatch(
                r"(?:この記事の)?要点(?:[（(].*[）)])?|ここだけ読めば[^\n]*", heading.group(1)
            ))
            continue
        if in_summary:
            prose = re.sub(r"^[ \t]*(?:[-*+] |\d+\. )", "", rendered[row]).strip()
            if re.search(r"TODO|TBD|FIXME|準備中|執筆中|未記入|未定|(?:あとで|後で)追記", prose, re.I):
                continue
            # A marker-only or tiny placeholder line is not a substantive summary.
            if len(re.findall(r"[^\W\d_]", prose)) >= 12:
                return True
    return False


def collect_issues(text: str) -> list[dict[str, Any]]:
    """制作中Markdownの検査。既定の構成要件を維持する。"""
    metadata, body = split_frontmatter(text)
    publication_date = publication_date_from_metadata(metadata)
    issues = _collect_content_issues(text)
    if len(text.strip()) < 400:
        issues.append({"severity": "warning", "code": "short_draft", "message": "draft is very short"})
    title_match = re.search(r"^title:[ \t]*(.*)$", metadata.get("__raw_frontmatter", ""), re.M)
    frontmatter_title = title_match.group(1).strip() if title_match else metadata.get("title", "")
    quote = ""
    for index, char in enumerate(frontmatter_title):
        if char in "\"'" and (index == 0 or frontmatter_title[index - 1] != "\\"):
            quote = "" if quote == char else char if not quote else quote
        elif char == "#" and not quote and (index == 0 or frontmatter_title[index - 1].isspace()):
            frontmatter_title = frontmatter_title[:index].strip()
            break
    title_is_quoted = len(frontmatter_title) >= 2 and frontmatter_title[0] == frontmatter_title[-1] and frontmatter_title[0] in "\"'"
    if title_is_quoted:
        frontmatter_title = frontmatter_title[1:-1].strip()
    non_string_title = not title_is_quoted and (
        frontmatter_title.lower() in {"true", "false", "yes", "no", "on", "off", ".nan", ".inf", "+.inf", "-.inf"}
        or frontmatter_title.startswith(("[", "{", "*", "&", "!", ">", "|", "- "))
        or bool(re.fullmatch(r"[-+]?(?:0[xX][0-9a-fA-F_]+|0[oO][0-7_]+|0[bB][01_]+|(?:\d[\d_]*(?:\.[\d_]*)?|\.[\d_]+)(?:[eE][-+]?\d[\d_]*)?)", frontmatter_title))
        or bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[Tt ]\S+)?", frontmatter_title))
    )
    if frontmatter_title.lower() in {"null", "~"} or non_string_title:
        frontmatter_title = ""
    if not re.search(r"^#\s+\S+", body, re.M) and not frontmatter_title:
        issues.append({"severity": "warning", "code": "missing_h1", "message": "本文H1またはfrontmatterのtitleがありません"})
    intro = body[:900]
    if not (re.search(r"(先に結論|結論から|この記事で.{0,80}(分かる|伝える|整理|やる)|要するに|持ち帰)", intro, re.S)
            or _has_early_summary_section(intro)):
        issues.append({
            "severity": "error",
            "code": "missing_early_takeaway",
            "message": "冒頭900字以内に、先に伝える結論または読後の持ち帰りがありません",
        })
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body) if part.strip() and not part.startswith("---")]
    prose_paragraphs = [part for part in paragraphs if not re.match(r"^(?:[-*+] |\d+\. )", part)]
    if any(len(re.sub(r"\s+", "", part)) > 500 for part in prose_paragraphs):
        issues.append({"severity": "warning", "code": "long_paragraph", "message": "500字を超える段落があります"})
    if len(re.findall(r"^##\s+", body, re.M)) < 2 and len(body) >= 1200:
        issues.append({"severity": "warning", "code": "few_section_headings", "message": "長文に対して小見出しが少なすぎます"})
    issues.extend(find_future_date_issues(body, publication_date))
    issues.extend(find_recheck_issues(body))
    return issues


def collect_production_structure_issues(text: str) -> list[dict[str, str]]:
    """Fail closed on heading structure needed by the live Note TOC."""
    body = re.sub(r"\A---\s*.*?\s*---\s*", "", text, count=1, flags=re.S)
    headings = [
        (len(match.group(1)), match.group(2).strip())
        for match in re.finditer(r"^(#{1,6})\s+(\S.*)$", body, re.M)
    ]
    issues: list[dict[str, str]] = []
    h2_count = sum(level == 2 for level, _ in headings)
    if len(body) >= 1200 and h2_count < 2:
        issues.append({
            "severity": "error",
            "code": "insufficient_section_headings",
            "message": "production_candidate の長文には、Note目次の親になるH2見出しが2件以上必要です",
        })

    previous_level: int | None = None
    seen_h2 = False
    for level, title in headings:
        if level == 1:
            previous_level = 1
            continue
        if level == 2:
            seen_h2 = True
        invalid = (level >= 3 and not seen_h2) or (
            previous_level is not None and level > previous_level + 1
        )
        if invalid:
            issues.append({
                "severity": "error",
                "code": "invalid_heading_hierarchy",
                "message": f"見出し階層が不正です: H{level} {title}",
            })
            break
        previous_level = level
    return issues



def check_draft(
    draft: Path, *, authorship_evidence: Path | None = None,
    prepublish_review_receipt: Path | None = None,
    article_id: str | None = None, conversation_id: str | None = None,
    settings_path: Path | None = None,
) -> dict[str, Any]:
    """CLIとレビュー入口で同じ原稿・文体・原文保持契約を検査する。"""
    raw = draft.read_bytes()
    text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    target_sha = hashlib.sha256(raw).hexdigest()
    history_evidence_sha = None
    coverage = None
    issues = apply_editorial_review(
        collect_issues(text), prepublish_review_receipt, text,
        article_id=article_id, conversation_id=conversation_id,
    )
    check_image_settings = _load_sibling_module("image_reference_gate").check_settings
    image_result = check_image_settings(settings_path, stage="qa", article_id=article_id)
    if image_result["status"] == "blocked":
        issues.append({"severity": "error", "code": "image_reference_blocked",
                       "message": "; ".join(image_result["errors"])})
    metadata, _ = split_frontmatter(text)
    lane = metadata.get("article_lane")
    if lane not in {"production_candidate", "exploratory_draft", "editor_fixture", "continuation_article"}:
        issues.append({"severity": "error", "code": "missing_or_invalid_article_lane", "message": "article_lane がないか未定義です"})
    if settings_path is None and lane in {"production_candidate", "continuation_article"}:
        issues.append({"severity": "error", "code": "history_learning_settings_required",
                       "message": "制作本文には採用settingsとarticle_idを明示してください"})
    if settings_path is not None:
        coverage = _load_sibling_module("note_review_coverage").check_from_settings(
            draft, settings_path, article_id)
        issues.extend({"severity": "error", "code": "review_coverage_blocked", "message": error}
                      for error in coverage["errors"])
        if coverage.get("hashes", {}).get("draft") not in (None, target_sha):
            issues.append({"severity": "error", "code": "review_coverage_version_mismatch",
                           "message": "レビュー網羅性とQA本文の版が不一致です"})
        try:
            check_history_learning_from_settings = _load_sibling_module("note_authorship_gate").check_history_learning_from_settings
            history = check_history_learning_from_settings(draft, settings_path, article_id, authorship_evidence)
            if history["status"] == "mechanical_ok":
                history_evidence_sha = history["hashes"].get("history_sources")
            if (history["status"] == "mechanical_ok"
                    and history["hashes"].get("target") != target_sha):
                issues.append({"severity": "error", "code": "draft_changed_during_check",
                               "message": "本文QAと履歴適用が別の本文版を参照しています"})
            issues.extend({"severity": "error", "code": error,
                           "message": "過去修正の回収と現在本文への適用が未確認です"
                           + (f"（{history['reason']}）" if history.get("reason") else "")} for error in history["errors"])
        except (OSError, ValueError, TypeError, KeyError, UnicodeError, AttributeError, RecursionError):
            issues.append({"severity": "error", "code": "history_learning_execution_failed",
                           "message": "履歴適用gateを実行できません"})
    fidelity = None
    if settings_path is not None and article_id:
        try:
            expected_fidelity, _ = read_workspace_settings(settings_path, article_id)
            fidelity = _load_sibling_module("provenance_label_check").check_conversation_fidelity(
                draft, expected_fidelity.get("conversation_fidelity_policy"), article_id, conversation_id)
            if fidelity.get("status") == "mechanical_ok" and fidelity.get("hashes", {}).get("draft") != target_sha:
                issues.append({"severity": "error", "code": "conversation_fidelity_version_mismatch",
                               "message": "全文レビューとQA本文の版が不一致です"})
            issues.extend({"severity": "error", "code": "conversation_fidelity_blocked", "message": error}
                          for error in fidelity["errors"])
        except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
            issues.append({"severity": "error", "code": "conversation_fidelity_execution_failed", "message": str(exc)})
    if lane in {"production_candidate", "continuation_article"}:
        try:
            if not isinstance(article_id, str) or not article_id.strip():
                raise ValueError(f"{lane} には article_id が必要です")
            read_workspace_settings(settings_path, article_id)
        except (OSError, ValueError, TypeError, RuntimeError, RecursionError, ImportError) as exc:
            issues.append({"severity": "error", "code": "workspace_style_unverified",
                           "message": f"外部settingsと文体参照の読み戻しが必要です: {exc}"})
    if lane == "production_candidate":
        issues.extend(collect_production_structure_issues(text))
        evidence = authorship_evidence or draft.with_suffix(".authorship.json")
        try:
            detail = evaluate(draft, evidence)
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            issues.append({"severity": "error", "code": "authorship_gate_execution_failed", "message": str(exc)})
        else:
            if (detail.get("snapshot_changed")
                    or (history_evidence_sha is not None
                        and detail.get("evidence_sha256") != history_evidence_sha)):
                issues.append({"severity": "error", "code": "authorship_snapshot_changed",
                               "message": "著者性検査中に本文または根拠が変更されました"})
            full_conversation_review = bool(fidelity and fidelity.get("status") == "mechanical_ok"
                                            and fidelity.get("hashes", {}).get("draft") == target_sha)
            if detail["unresolved_count"] and not full_conversation_review:
                issues.append({"severity": "error", "code": "unverified_personal_voice",
                               "message": f"本人語り {detail['unresolved_count']} 件に根拠確認がありません"})
            if detail["shortening"]["overall"] == "blocked" and not full_conversation_review:
                issues.append({"severity": "error", "code": "authorship_preservation_blocked",
                               "message": "比較元の指定と原文保持の検査を通過していません",
                               "detail": detail["shortening"]})
    if draft.read_bytes() != raw:
        issues.append({"severity": "error", "code": "draft_changed_during_check",
                       "message": "検査中に本文が変更されました"})
    if history_evidence_sha is not None:
        evidence = authorship_evidence or draft.with_suffix(".authorship.json")
        if hashlib.sha256(evidence.read_bytes()).hexdigest() != history_evidence_sha:
            issues.append({"severity": "error", "code": "history_evidence_changed_during_check",
                           "message": "本文QAと履歴適用の根拠版が変更されました"})
    if coverage is not None:
        issues.extend({"severity": "error", "code": "review_coverage_input_changed", "message": error}
                      for error in _load_sibling_module("note_review_coverage").recheck(coverage))
    overall = "error" if any(i["severity"] == "error" for i in issues) else (
        "review_required" if any(i["severity"] == "review_required" for i in issues)
        else ("warning" if issues else "ok")
    )
    return {"draft": str(draft), "overall": overall, "issues": issues, "review_coverage": coverage}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("draft", type=Path)
    parser.add_argument("--fix", action="store_true", help="Remove HTML comments only; other issues remain manual.")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--authorship-evidence", type=Path)
    parser.add_argument("--article-id")
    parser.add_argument("--conversation-id")
    parser.add_argument("--prepublish-review-receipt", type=Path)
    parser.add_argument("--settings", type=Path, help="外部workspace設定と文体参照を読み戻す")
    args = parser.parse_args()
    if args.fix:
        text = re.sub(r"<!--.*?-->", "", args.draft.read_text(encoding="utf-8"), flags=re.S)
        args.draft.write_text(text, encoding="utf-8", newline="\n")
    result = check_draft(args.draft, authorship_evidence=args.authorship_evidence,
                         article_id=args.article_id, conversation_id=args.conversation_id,
                         prepublish_review_receipt=args.prepublish_review_receipt,
                         settings_path=args.settings)
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(f"overall={result['overall']}")
        for issue in result["issues"]:
            print(f"{issue['severity']}:{issue['code']} {issue['message']}")
    return 1 if result["overall"] in {"error", "review_required"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
