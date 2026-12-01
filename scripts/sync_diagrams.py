"""Keeps Mermaid diagrams embedded in Markdown identical to their .mmd sources.

    python scripts/sync_diagrams.py           rewrite every embedded copy from its source
    python scripts/sync_diagrams.py --check   exit 1 if any copy differs (CI, "Lint and Secret Scan")

A copy is a ```mermaid block directly after a marker line naming its source, relative to the Markdown file:

    <!-- mermaid-source: architecture/05-erd.mmd -->
    ```mermaid
    ...
    ```

The .mmd files are the sources CI renders. Markdown copies exist only so GitHub shows the diagrams inline.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
BLOCK = re.compile(r"(<!-- mermaid-source: (?P<src>[^ ]+) -->\n```mermaid\n)(?P<body>.*?)(\n```)", re.S)


def main():
    check = "--check" in sys.argv[1:]
    problems, changed = [], []
    for doc in DOCS:
        text = doc.read_text(encoding="utf-8").replace("\r\n", "\n")

        def replace(match, doc=doc):
            source = (doc.parent / match["src"]).resolve()
            if not source.is_file():
                problems.append(f"{doc.relative_to(ROOT)}: missing source {match['src']}")
                return match[0]
            body = source.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip("\n")
            if body != match["body"]:
                problems.append(f"{doc.relative_to(ROOT)}: copy of {match['src']} differs from the source")
            return match[1] + body + match[4]

        updated = BLOCK.sub(replace, text)
        if updated != text and not check:
            doc.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(str(doc.relative_to(ROOT)))
    if check:
        for line in problems:
            print(line)
        print("Embedded diagrams match their sources." if not problems else
              "Run `python scripts/sync_diagrams.py` and commit the result.")
        return 1 if problems else 0
    for name in changed:
        print(f"updated {name}")
    missing = [p for p in problems if "missing source" in p]
    for line in missing:
        print(line)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
