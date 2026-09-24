# file: ch12_documents/chunker.py
"""Structure-aware chunking of policy wordings (Markdown with page markers).

Policy: a chunk never crosses a heading or a page marker, and a long
section is split at paragraph (clause) boundaries once it passes
MAX_CHARS. Each chunk keeps its section title, page, position and the
document version as metadata. Its id is a hash of document, section and
text, so it is stable across runs.
"""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

PAGE = re.compile(r"<!--\s*page:\s*(\d+)\s*-->")
HEADING = re.compile(r"^#{2,3}\s+(.+)")
MAX_CHARS = 700


@dataclass(frozen=True)
class Chunk:
    doc: str  # document file stem, e.g. kestrelford-cyber-policy
    version: str  # form and edition as printed, e.g. Form KF-CY-02 (02/26)
    section: str
    page: int
    index: int  # position in the document, from 0
    text: str

    @property
    def chunk_id(self) -> str:
        """Same document + section + text -> same id, every run."""
        key = "|".join((self.doc, self.section, self.text))
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def chunk_document(path: Path) -> tuple[str, str, list[Chunk]]:
    """Return (title, version, chunks) for one Markdown document."""
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip()
    version = next(line for line in lines[1:] if line.strip()).split(". ")[0]
    chunks: list[Chunk] = []
    buffer: list[str] = []
    state = {"page": 1, "start": 1, "section": title}

    def flush():
        body = "\n".join(buffer).strip()
        if body:
            chunks.append(Chunk(path.stem, version, state["section"],
                                state["start"], len(chunks), body))
        buffer.clear()

    for line in lines[1:]:
        if match := PAGE.fullmatch(line.strip()):
            flush()  # never let a chunk span two pages
            state["page"] = int(match[1])
        elif match := HEADING.match(line):
            flush()
            state["section"] = match[1].strip()
        else:
            long_enough = len("\n".join(buffer)) > MAX_CHARS
            lead_in = buffer and buffer[-1].rstrip().endswith(":")
            if not line.strip() and long_enough and not lead_in:
                flush()  # paragraph boundary, but keep a list with its lead-in
                continue
            if not buffer:
                state["start"] = state["page"]
            buffer.append(line)
    flush()
    return title, version, chunks


if __name__ == "__main__":
    from ekai.paths import DOCS_DIR

    title, version, chunks = chunk_document(
        DOCS_DIR / "kestrelford-commercial-property-policy.md")
    print(f"{title} | {version} | {len(chunks)} chunks")
    for c in chunks:
        first = c.text.splitlines()[0][:34]
        print(f"{c.index:>2} p{c.page} {c.chunk_id} {c.section[:22]:<22} "
              f"{len(c.text):>4}  {first}")
