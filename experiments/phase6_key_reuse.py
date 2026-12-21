"""Phase 6 (EXPLORATORY): key reuse, self-mapping, shape pairs, glyph inventory. See configs/phase6/key_reuse.yaml.

Target decipherments (strings) go only to private/phase6/ (git-ignored); results/ gets scores, p-values and hashes.
This script never prints a target string. Each (cipher, variant, key) run against a target gets a ledger row.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.controls import invert_key, parse_key_js, read_grid  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args, sha256_file  # noqa: E402

LATIN = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def decipher(codes, key):
    """List of letters or None (gap) per position."""
    return [key[c] if c in key else None for c in codes]


def segments(letters):
    segs, cur = [], []
    for x in letters:
        if x is None:
            if cur:
                segs.append("".join(cur))
            cur = []
        else:
            cur.append(x)
    if cur:
        segs.append("".join(cur))
    return segs


def score(letters, lm):
    segs = segments(letters)
    n = sum(len(s) for s in segs)
    return (sum(lm.score_str(s) for s in segs) / n) if n else float("nan"), segs


def permuted_keys(key, rng, n):
    syms = sorted(key)
    vals = np.array([key[s] for s in syms])
    for _ in range(n):
        yield dict(zip(syms, rng.permutation(vals)))


def null_scores(codes, key, lm, rng, n, words=None):
    s, cov = np.empty(n), np.empty(n)
    for i, k in enumerate(permuted_keys(key, rng, n)):
        s[i], segs = score(decipher(codes, k), lm)
        if words is not None:
            t = "".join(segs)
            cov[i] = P.word_coverage(t, words)
    return s, cov


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    with Run("phase6_key_reuse", args, cfg) as run:
        R = run.result
        R["label"] = "EXPLORATORY (Phase 6): not preregistered; not evidence until amended and re-tested on fresh controls"
        P.verify_model(pr)
        lm = P.get_lm(str(ROOT / pr["scoring"]["model_file"]))
        ctx = P.control_context(pr)
        words = P.training_words(ctx["zip"])
        thr = cfg["meaningful_cov_threshold"]
        kjs = parse_key_js(ROOT / cfg["key_js"])
        keys = {}
        for name, field in [("Z408", "letters408"), ("Z340", "letters340")]:
            inv = invert_key(kjs[field])
            assert all(len(v) == 1 for v in inv.values()), "key with several letters for one symbol"
            keys[name] = {s: v[0] for s, v in inv.items()}
        R["keys"] = {k: {"symbols": len(v), "source": cfg["key_js"], "sha256": sha256_file(ROOT / cfg["key_js"])} for k, v in keys.items()}
        glyphs = json.loads((ROOT / "transcriptions" / "symbols.json").read_text())["glyphs"]
        g2a = {g: v.get("ascii") for g, v in glyphs.items()}

        # ---------------- E1 key reuse on targets
        rng = np.random.default_rng([args.seed, 1])
        e1, priv, rows = {}, {}, []
        for cipher in ["Z13", "Z32"]:
            for vid, seq in P.load_variants(pr, cipher).items():
                codes = [g2a[g] for g in seq]
                for kname, key in keys.items():
                    letters = decipher(codes, key)
                    s, segs = score(letters, lm)
                    text = "".join(segs)
                    cov = P.word_coverage(text, words)
                    ns, ncov = null_scores(codes, key, lm, rng, cfg["null_permutations"], words)
                    k = f"{vid}|key{kname}"
                    e1[k] = {"N": len(codes), "keyed_positions": sum(x is not None for x in letters),
                             "segments": len(segs), "s": round(s, 6), "word_coverage": round(cov, 4),
                             "p_score": float((1 + np.sum(ns >= s)) / (len(ns) + 1)),
                             "null_s_quantiles_50_95_99": [float(np.quantile(ns, q)) for q in (0.5, 0.95, 0.99)],
                             "null_share_cov_ge_threshold": float(np.mean(ncov >= thr)),
                             "p_coverage": float((1 + np.sum(ncov >= cov)) / (len(ncov) + 1)),
                             "plaintext_sha256": hashlib.sha256(text.encode()).hexdigest()}
                    priv[k] = {"letters": "".join(x if x else "?" for x in letters)}
                    rows.append({"trial_id": f"P6-E1-{vid}-key{kname}", "timestamp": run.meta["start_utc"], "phase": "6",
                                 "cipher": cipher, "method": f"exploratory_key_reuse_{kname}",
                                 "parameters_hash": hashlib.sha256(json.dumps({"method": "key_reuse", "key": kname,
                                                                               "variant": vid}).encode()).hexdigest()[:16],
                                 "transcription_variant": vid, "corpus": f"brown_order5:{pr['scoring']['model_sha256'][:12]}",
                                 "seed": str(args.seed), "git_commit": run.meta["git"]["commit"],
                                 "result_file": "phase6/key_reuse.json", "status": "complete"})
        m = len(e1)
        for v in e1.values():
            v["p_score_bonferroni_within_E1"] = min(1.0, v["p_score"] * m)
        R["E1_key_reuse"] = {"tests": m, "results": e1}

        # ---------------- E1 positive control: own key on windows of the solved ciphers
        pc = cfg["positive_control"]
        rng2 = np.random.default_rng([args.seed, 2])
        cts = {"Z408": read_grid(ROOT / cfg["ct_files"]["Z408"])[: cfg["z408_solved_length"]],
               "Z340": read_grid(ROOT / cfg["ct_files"]["Z340"])}
        pos = {}
        for cname, ct in cts.items():
            for L in pc["lengths"]:
                ps = []
                for _ in range(pc["windows_per_length"]):
                    a = int(rng2.integers(0, len(ct) - L + 1))
                    codes = list(ct[a:a + L])
                    s, _ = score(decipher(codes, keys[cname]), lm)
                    ns, _ = null_scores(codes, keys[cname], lm, rng2, pc["null_permutations"])
                    ps.append((1 + np.sum(ns >= s)) / (len(ns) + 1))
                ps = np.array(ps)
                pos[f"{cname}|L{L}"] = {"windows": len(ps), "median_p": float(np.median(ps)),
                                       "share_p_lt_0.01": float(np.mean(ps < 0.01)),
                                       "share_p_lt_0.05": float(np.mean(ps < 0.05)),
                                       "note": "Z340 windows are in as-written order, i.e. transposed plaintext" if cname == "Z340" else ""}
        R["E1_positive_control"] = pos

        # ---------------- E2 self-mapping
        rng3 = np.random.default_rng([args.seed, 3])
        e2 = {}
        for kname, key in keys.items():
            lat = sorted(s for s in key if s in LATIN)
            obs = sum(key[s] == s for s in lat)
            null = np.array([sum(k[s] == s for s in lat) for k in permuted_keys(key, rng3, cfg["self_map_permutations"])])
            e2[kname] = {"latin_capital_symbols": len(lat), "self_mapped": obs, "self_mapped_symbols": [s for s in lat if key[s] == s],
                         "null_mean": float(null.mean()), "p_ge": float((1 + np.sum(null >= obs)) / (len(null) + 1)),
                         "p_le": float((1 + np.sum(null <= obs)) / (len(null) + 1))}
        R["E2_self_mapping"] = e2

        # ---------------- E3 shape pairs
        e3 = {}
        for kname, key in keys.items():
            vals = list(key.values())
            letters, cnt = np.unique(vals, return_counts=True)
            p_same = float(sum(c * (c - 1) for c in cnt) / (len(vals) * (len(vals) - 1)))
            e3[kname] = {"pairs": {f"{a}/{b}": (key.get(a) == key.get(b) if a in key and b in key else None) for a, b in cfg["shape_pairs"]},
                         "chance_two_random_symbols_same_letter": p_same}
        R["E3_shape_pairs"] = e3

        # ---------------- E4 inventory
        ctsyms = {c: set(ct) for c, ct in cts.items()}
        ctsyms["Z408"] = set(read_grid(ROOT / cfg["ct_files"]["Z408"]))
        inv = {}
        for cipher in ["Z13", "Z32"]:
            seq = P.load_variants(pr, cipher)[f"{cipher}.canonical"]
            types = sorted(set(seq))
            cls = {}
            for g in types:
                v = glyphs[g]
                c = ("latin_normal" if v["ascii"] in LATIN and v.get("orientation") == "normal" and v["shape"].startswith("Latin")
                     else "latin_mirrored" if v.get("orientation") == "mirrored" else "other")
                cls[g] = c
            inv[cipher] = {"types": len(types),
                           "by_class": {c: sum(1 for x in cls.values() if x == c) for c in ["latin_normal", "latin_mirrored", "other"]},
                           "absent_from_Z408_and_Z340": [g for g in types if g2a[g] not in ctsyms["Z408"] | ctsyms["Z340"]],
                           "absent_from_Z408": [g for g in types if g2a[g] not in ctsyms["Z408"]],
                           "absent_from_Z340": [g for g in types if g2a[g] not in ctsyms["Z340"]]}
        z13t = set(P.load_variants(pr, "Z13")["Z13.canonical"]); z32t = set(P.load_variants(pr, "Z32")["Z32.canonical"])
        inv["shared_Z13_Z32"] = sorted(z13t & z32t)
        R["E4_inventory"] = inv

        out = ROOT / "private" / "phase6" / "key_reuse_targets.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(priv, indent=1) + "\n")
        R["private_file"] = "private/phase6/key_reuse_targets.json (git-ignored; target strings)"
        ledger.append(rows)
        R["ledger_rows_appended"] = [r["trial_id"] for r in rows]


if __name__ == "__main__":
    main()
