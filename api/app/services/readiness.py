"""How complete the evidence is. It says nothing about whether the work is good."""

INCOMPLETE = "Incomplete"
OPEN_ISSUES = "Complete with open issues"
FOR_REVIEW = "Complete for review"
NOTE = "This describes evidence completeness only."


def readiness(fields: list, report: dict, open_questions: int) -> dict:
    required = [f for f in fields if f.required]
    confirmed = sum(f.status == "confirmed" for f in required)
    kinds = [item["kind"] for item in report["missing"]]

    issues = {
        "contradictions": len(report["contradictions"])
        + len(report.get("observations", [])),
        "unverified_values": sum(f.status == "unverified" for f in fields),
        "failed_rules": report["summary"]["fail"],
        "open_questions": open_questions,
        "unreadable": sum(not u["retaken"] for u in report.get("unreadable", [])),
        "not_captured": sum(
            kind in ("not_observed", "skipped_step", "waived") for kind in kinds
        ),
    }
    if "field" in kinds or "photo" in kinds:
        status = INCOMPLETE
    elif any(issues.values()):
        status = OPEN_ISSUES
    else:
        status = FOR_REVIEW

    percent = round(100 * confirmed / len(required)) if required else 100
    return {
        "status": status,
        "confirmed_percent": percent,
        "issues": issues,
        "note": NOTE,
    }
