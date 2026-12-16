"""Bundle the Coder 1-2 handoff: the note, its derived data and everything needed to rerun it.

Render the note first (teams/Coder1-2-handoff.html -> .pdf, e.g. with Edge --print-to-pdf).
Like build_team_note.py, the Torres archive in raw/published/ is left out; rerun
check_published_labels.py --download to restore it before analyse_handoff.py.
"""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "teams" / "Coder1-2-handoff-data.zip"
HISTORY_FIELDS = ("blockHash", "blockNumber", "hash", "transactionIndex", "from", "to", "gas",
                  "gasUsed", "gasPrice", "isError", "input")


def main():
    summary = json.loads((ROOT / "data/handoff_summary.json").read_text(encoding="utf-8"))
    if summary["jam_block_count"] != 11 or summary["sliding_window"]["extended_deadline_block"] != 6191915:
        raise ValueError("Review teams/Coder1-2-handoff.html against the latest handoff_summary.json")
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as archive:
        for name in ("Coder1-2-handoff.pdf", "Coder1-2-handoff.html"):
            archive.write(ROOT / "teams" / name, name)
        archive.write(ROOT / "README.md", "README.md")
        for folder, pattern in [("data", "*.csv"), ("data", "*.json"), ("figures", "*.png"),
                                ("scripts", "*.py"), ("raw", "*")]:
            for path in sorted((ROOT / folder).rglob(pattern)):
                relative = str(path.relative_to(ROOT)).replace("\\", "/")
                if not path.is_file() or path.parent.name in ("published", "__pycache__"):
                    continue
                if path.name == "contract_history.json":
                    history = json.loads(path.read_text(encoding="utf-8"))
                    history["result"] = [{key: tx[key] for key in HISTORY_FIELDS} for tx in history["result"]]
                    archive.writestr(relative, json.dumps(history))
                elif not relative.endswith(".tmp"):
                    archive.write(path, relative)
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
