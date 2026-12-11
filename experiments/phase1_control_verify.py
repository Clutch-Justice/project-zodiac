"""Phase 1, task P1-T01: compare Z408/Z340 ciphertexts, plaintexts and keys across two published
machine-readable sources and the prior AI package. Report every difference; correct nothing.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from zodiac import stats as S  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args, sha256_file  # noqa: E402
from phase0_independent_checks import extract_prior_keys  # noqa: E402


def read_grid(path: Path) -> str:
    raw = path.read_bytes().decode("ascii")
    rows = [r for r in re.split(r"\r?\n", raw) if r != ""]
    return "".join(rows)


def key_from_pairs(ct: str, pt: str):
    """symbol -> set of letters seen. A well-formed key maps each symbol to exactly one letter."""
    k = defaultdict(set)
    for c, p in zip(ct, pt):
        k[c].add(p)
    return k


def diffs(a: str, b: str):
    out = [{"pos_1based": i + 1, "a": x, "b": y} for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if len(a) != len(b):
        out.append({"length": [len(a), len(b)]})
    return out


def parse_key_js(path: Path):
    txt = path.read_text()
    out = {}
    for name in ["letters408", "letters340"]:
        m = re.search(r'"%s"\s*:\s*(\{.*?\})' % name, txt, re.S)
        out[name] = json.loads(m.group(1))
    return out


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase1_control_verify", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (comparison of published sources; no corrections applied)"
        data = {}
        for src, spec in cfg["published"].items():
            d = ROOT / spec["dir"]
            data[src] = {}
            for cipher in ["Z408", "Z340"]:
                data[src][cipher] = {k: read_grid(d / v) for k, v in spec[cipher].items()}
            R.setdefault("files", {})[src] = {p.name: sha256_file(p) for p in sorted(d.iterdir())}
        keyjs = parse_key_js(ROOT / cfg["published"]["keyviz"]["dir"] / cfg["published"]["keyviz"]["key_js"])

        prior_C = json.loads((ROOT / cfg["prior_ai"]["ciphertexts"]).read_text())
        prior_K, prior_P = extract_prior_keys(ROOT / cfg["prior_ai"]["script"])
        tail = cfg["z408_unsolved_tail_start"]

        cmp = {}
        for cipher in ["Z408", "Z340"]:
            kv, az = data["keyviz"][cipher], data["azdecrypt"][cipher]
            c = {}
            c["lengths"] = {f"{s}.{k}": len(v) for s in data for k, v in data[s][cipher].items()}
            c["distinct_symbols"] = {s: len(set(data[s][cipher]["ct"])) for s in data}
            c["ct_keyviz_vs_azdecrypt"] = diffs(kv["ct"], az["ct"])
            c["pt_ct_order_keyviz_vs_azdecrypt"] = diffs(kv["pt_ct_order"], az["pt_ct_order"])
            if cipher == "Z340":
                c["pt_reading_order_keyviz_vs_azdecrypt"] = diffs(kv["pt_reading_order"], az["pt_reading_order"])
            c["ct_prior_vs_keyviz"] = diffs(prior_C[cipher], kv["ct"])
            c["ct_prior_vs_azdecrypt"] = diffs(prior_C[cipher], az["ct"])
            c["isomorph_pattern_equal"] = {
                "prior_vs_keyviz": S.pattern(prior_C[cipher]) == S.pattern(kv["ct"]),
                "prior_vs_azdecrypt": S.pattern(prior_C[cipher]) == S.pattern(az["ct"]),
                "keyviz_vs_azdecrypt": S.pattern(kv["ct"]) == S.pattern(az["ct"]),
            }
            c["pt_prior_vs_keyviz_ct_order"] = diffs(prior_P[cipher], kv["pt_ct_order"])
            c["pt_prior_vs_azdecrypt_ct_order"] = diffs(prior_P[cipher], az["pt_ct_order"])
            # Key well-formedness: does each source's ct/pt pairing define a function symbol -> letter?
            n_check = tail - 1 if cipher == "Z408" else None
            for s in data:
                ct, pt = data[s][cipher]["ct"], data[s][cipher]["pt_ct_order"]
                k = key_from_pairs(ct[:n_check], pt[:n_check])
                c[f"key_conflicts_{s}"] = {sym: sorted(ls) for sym, ls in k.items() if len(ls) > 1}
            # Explicit key in assets_data.js vs ct/pt pairing of the same repo
            js = keyjs["letters408" if cipher == "Z408" else "letters340"]
            sym2let = {sym: let for let, syms in js.items() for sym in syms}
            dup = [sym for let, syms in js.items() for sym in syms if list(sym2let).count(sym) > 1]
            implied = "".join(sym2let.get(x, "?") for x in kv["ct"])
            c["keyjs_symbols"] = len(sym2let)
            c["keyjs_covers_all_ct_symbols"] = set(kv["ct"]) <= set(sym2let)
            c["keyjs_decrypt_vs_keyviz_pt"] = diffs(implied[:n_check], kv["pt_ct_order"][:n_check])
            c["keyjs_decrypt_vs_azdecrypt_pt"] = diffs(implied[:n_check], az["pt_ct_order"][:n_check])
            c["prior_key_vs_keyjs"] = {sym: [prior_K[cipher].get(sym), sym2let.get(sym)]
                                       for sym in sorted(set(prior_K[cipher]) | set(sym2let))
                                       if prior_K[cipher].get(sym) != sym2let.get(sym)}
            if cipher == "Z408":
                c["z408_unsolved_tail"] = {s: data[s]["Z408"]["pt_ct_order"][tail - 1:] for s in data}
                c["z408_unsolved_tail"]["prior"] = prior_P["Z408"][tail - 1:]
            cmp[cipher] = c
        R["comparison"] = cmp
        # Context for each Z408 ciphertext disagreement: the symbol in each source and its key letter.
        ctx = []
        for d in cmp["Z408"]["ct_keyviz_vs_azdecrypt"]:
            if "pos_1based" in d:
                i = d["pos_1based"] - 1
                ctx.append({"pos_1based": i + 1, "row": i // 17 + 1, "col": i % 17 + 1,
                            "keyviz_symbol": data["keyviz"]["Z408"]["ct"][i],
                            "azdecrypt_symbol": data["azdecrypt"]["Z408"]["ct"][i],
                            "prior_symbol": prior_C["Z408"][i],
                            "keyviz_pt": data["keyviz"]["Z408"]["pt_ct_order"][i],
                            "azdecrypt_pt": data["azdecrypt"]["Z408"]["pt_ct_order"][i]})
        R["z408_ct_disagreements"] = ctx
        R["summary"] = {
            cipher: {
                "ct_sources_agree": not cmp[cipher]["ct_keyviz_vs_azdecrypt"],
                "ct_prior_matches": [s for s in ["keyviz", "azdecrypt"] if not cmp[cipher][f"ct_prior_vs_{s}"]],
                "pt_sources_agree": not cmp[cipher]["pt_ct_order_keyviz_vs_azdecrypt"],
                "pt_prior_matches": [s for s in ["keyviz", "azdecrypt"] if not cmp[cipher][f"pt_prior_vs_{s}_ct_order"]],
                "prior_key_matches_keyjs": not cmp[cipher]["prior_key_vs_keyjs"],
            } for cipher in cmp
        }


if __name__ == "__main__":
    main()
