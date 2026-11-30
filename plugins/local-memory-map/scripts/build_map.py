"""Build a self-contained interactive map of a selected folder of Markdown notes."""
import argparse
import json
import os
import re
from datetime import date, datetime
from pathlib import Path

EXCLUDED = {"node_modules", "dist", "build", "credentials", "secrets", "sessions", "transcripts", "vendor", "private-keys"}
SENSITIVE = re.compile(r"(?:password|credential|secret|api[-_ ]?key|access[-_ ]?token|private[-_ ]?key)", re.I)
STOP = set("with that this from they have your into about were what their when which then there notes note".split())


def read_sections(root, output):
    nodes = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d.lower() not in EXCLUDED and not d.startswith(".")
                          and not SENSITIVE.search(d) and not (Path(current) / d).is_symlink())
        for name in sorted(files):
            path = Path(current) / name
            if (path.suffix.lower() != ".md" or name.startswith(".") or path.is_symlink()
                    or path == output or SENSITIVE.search(name) or path.stat().st_size > 512_000):
                continue
            lines = path.read_text(errors="replace").splitlines()
            title, line, body = path.stem, 1, []
            dated = re.search(r'\b\d{4}-\d{2}-\d{2}\b', path.stem)
            day = dated[0] if dated else date.fromtimestamp(path.stat().st_mtime).isoformat()
            for i, value in enumerate(lines + ["# "], 1):
                heading = re.match(r"^#{1,6}\s+(.*)", value)
                if heading:
                    if body or line > 1:
                        excerpt = " ".join(body)[:360]
                        terms = re.findall(r"[\w'-]{3,}", (title + " " + excerpt).lower())
                        nodes.append(dict(title=title, source=path.relative_to(root).as_posix(),
                                          line=line, day=day, text=excerpt, tags=sorted(set(terms)-STOP)))
                    title, line, body = heading[1], i, []
                elif value.strip():
                    body.append(value.strip())
    return nodes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--query", default="")
    args = parser.parse_args()
    root = args.notes.resolve(strict=True)
    if not root.is_dir():
        parser.error("Select a folder of Markdown notes.")
    nodes = read_sections(root, args.output.resolve())
    template = Path(__file__).with_name("map.html").read_text()
    payload = json.dumps(dict(nodes=nodes, query=args.query, built=datetime.now().isoformat(timespec="seconds")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(template.replace("/*PAYLOAD*/", payload.replace("<", "\\u003c")))
    print(f"{len(nodes)} sections indexed in {args.output}")


if __name__ == "__main__":
    main()
