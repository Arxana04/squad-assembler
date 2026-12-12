#!/usr/bin/env python3
"""Build a deterministic, allowlisted Agent Skill distribution."""

from pathlib import Path
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parent
SKILL = ROOT / "skill" / "squad-assembler"
OUTPUT = ROOT / "dist" / "skill.zip"
RESOURCES = {
    "agents": ("openai.yaml",),
    "assets": ("demo-brief.json", "demo-candidates.json", "demo-funnel.json"),
    "references": ("company-rules.md", "privacy.md", "sourcing-and-evidence.md", "sources.json", "workflow.md"),
    "references/practices": (
        "permanent-recruitment.md", "contract-staffing.md", "executive-search.md",
        "volume-hiring.md", "talent-pool-analysis.md", "rpo.md",
    ),
    "schemas": (
        "allocation.schema.json", "brief.schema.json", "candidate-export.schema.json",
        "candidate-pool.schema.json", "funnel.schema.json",
    ),
    "scripts": (
        "allocation.py", "contracts.py", "matching.py", "planning.py",
        "practices.py", "requirements-pdf.txt", "resumes.py", "squad.py",
    ),
}


def build():
    files = {"SKILL.md": SKILL / "SKILL.md", "LICENSE": ROOT / "LICENSE"}
    for directory, names in RESOURCES.items():
        for name in names:
            filename = f"{directory}/{name}"
            files[filename] = SKILL / filename
    for path in files.values():
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError(f"missing or unsafe package resource: {path}")
    OUTPUT.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=OUTPUT.parent, prefix=".skill-", delete=False) as temporary:
        temp_path = Path(temporary.name)
    try:
        with ZipFile(temp_path, "w", compression=ZIP_STORED) as archive:
            for filename, path in sorted(files.items()):
                entry = ZipInfo(f"squad-assembler/{filename}")
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, path.read_bytes())
        temp_path.replace(OUTPUT)
    finally:
        temp_path.unlink(missing_ok=True)
    return OUTPUT


if __name__ == "__main__":
    print(build())
