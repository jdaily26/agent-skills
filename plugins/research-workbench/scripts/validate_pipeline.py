#!/usr/bin/env python3
"""Validate Run a Research Study's specialist pipeline and safety-critical invariants."""

from pathlib import Path
import re
import sys


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = PLUGIN_ROOT / "skills"
STAGES = [
    "research-question-architect",
    "research-landscape-scout",
    "research-evidence-executor",
    "research-analysis-packager",
    "adversarial-research-reviewer",
    "research-qa-gatekeeper",
    "publication-strategist",
]


def frontmatter_name(text: str) -> str | None:
    match = re.search(r"(?m)^name:\s*['\"]?([^'\"\n]+)", text)
    return match.group(1).strip() if match else None


def require(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def main() -> int:
    failures: list[str] = []
    expected = ["research-workbench", *STAGES]
    skill_text: dict[str, str] = {}

    for skill_name in expected:
        path = SKILLS_ROOT / skill_name / "SKILL.md"
        require(path.is_file(), f"missing {path.relative_to(PLUGIN_ROOT)}", failures)
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        skill_text[skill_name] = text
        require(
            frontmatter_name(text) == skill_name,
            f"frontmatter name mismatch for {skill_name}",
            failures,
        )

    orchestrator = skill_text.get("research-workbench", "")
    positions = [orchestrator.find(f"`{stage}`") for stage in STAGES]
    require(all(position >= 0 for position in positions), "orchestrator omits a stage", failures)
    require(positions == sorted(positions), "orchestrator stage order is invalid", failures)
    require("research-qa-gatekeeper` returns CONTINUE" in orchestrator, "missing QA rework route", failures)
    require("explicit user approval" in orchestrator, "missing public-action approval boundary", failures)

    qa = skill_text.get("research-qa-gatekeeper", "")
    require("The first line must be the command" in qa, "QA decision is not machine-clear", failures)
    require("STOP" in qa and "CONTINUE" in qa, "QA decision lacks STOP or CONTINUE", failures)

    publication = skill_text.get("publication-strategist", "")
    require(
        "Do not submit, post, upload, email, or make public changes without explicit user approval" in publication,
        "publication skill lacks explicit approval boundary",
        failures,
    )

    contract = SKILLS_ROOT / "research-workbench" / "references" / "project-contract.md"
    require(contract.is_file(), "missing project contract", failures)
    if contract.is_file():
        contract_text = contract.read_text(encoding="utf-8")
        require("Evidence Grades" in contract_text, "project contract lacks evidence grades", failures)
        require("Completion Boundary" in contract_text, "project contract lacks completion boundary", failures)

    if failures:
        print("Run a Research Study validation failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print(f"Run a Research Study validation passed: {len(expected)} skills and all pipeline gates verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
