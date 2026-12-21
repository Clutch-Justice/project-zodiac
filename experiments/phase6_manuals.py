"""Phase 6 (EXPLORATORY): chapter list and term counts from full texts of pre-1970 cipher manuals in sources/manuals/."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac.runmeta import Run, load_config, parse_args, sha256_file  # noqa: E402


def body(text: str) -> str:
    a = text.index("*** START OF THE PROJECT GUTENBERG EBOOK")
    b = text.index("*** END OF THE PROJECT GUTENBERG EBOOK")
    return text[text.index("\n", a) + 1:b]


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase6_manuals", args, cfg) as run:
        run.result["label"] = "EXPLORATORY (Phase 6)"
        out = {}
        for name, m in cfg["manuals"].items():
            got = sha256_file(ROOT / m["file"])
            if got != m["sha256"]:
                raise RuntimeError(f"{name}: sha256 {got} != {m['sha256']}")
            lines = body((ROOT / m["file"]).read_text()).splitlines()
            chapters = []
            for i, ln in enumerate(lines):
                if re.fullmatch(r"CHAPTER [IVXLC]+", ln.strip()):
                    chapters.append({"chapter": ln.strip(), "title": lines[i + 1].strip(), "line": i})
            def chapter_of(i):
                c = None
                for ch in chapters:
                    if ch["line"] <= i:
                        c = ch["chapter"]
                return c or "front matter"
            terms = {}
            for t, rx in cfg["terms"].items():
                hits = [i for i, ln in enumerate(lines) if re.search(rx, ln, re.I)]
                by = {}
                for i in hits:
                    by[chapter_of(i)] = by.get(chapter_of(i), 0) + 1
                terms[t] = {"regex": rx, "lines_matching": len(hits), "by_chapter": by}
            out[name] = {"citation": m["citation"], "sha256": got, "body_lines": len(lines),
                         "chapters": [{k: c[k] for k in ("chapter", "title")} for c in chapters], "terms": terms}
        run.result["manuals"] = out


if __name__ == "__main__":
    main()
