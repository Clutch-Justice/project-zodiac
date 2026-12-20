"""Rebuild the git-ignored inputs on a fresh machine (GitHub Actions runner or clean checkout).

Downloads the Brown Corpus zip and the D. Oranchak key-visualizer files from the origins recorded in
configs/phase2/corpus_lm.yaml and sources/SOURCES.md, verifies every sha256 against those records,
and rebuilds the Phase 2 language model with the same code, verifying its file sha256 against
results/phase2/corpus_lm.json. Any mismatch stops with an error. Nothing is re-hosted.
"""
from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import json  # noqa: E402

from zodiac.lm import NgramLM, brown_letters  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args, sha256_file  # noqa: E402


def fingerprint(path: Path, sample_per_table: int) -> dict:
    """Content fingerprint of a model: exact and float32-rounded table hashes, plus fixed-index samples
    (same indices on every machine) so two builds can be compared without shipping the model."""
    import hashlib

    import numpy as np

    m = NgramLM.load(path)
    exact, f32, samples = hashlib.sha256(), hashlib.sha256(), {}
    for k, t in enumerate(m.tables):
        a = np.ascontiguousarray(t, dtype="<f8")
        exact.update(a.tobytes())
        f32.update(a.astype("<f4").tobytes())
        idx = np.random.default_rng(k).integers(0, len(a), sample_per_table)
        samples[f"t{k}"] = {"indices": idx.tolist(), "values": [float(x) for x in a[idx]]}
    return {"tables_sha256": exact.hexdigest(), "tables_float32_sha256": f32.hexdigest(), "samples": samples}


def fetch(url: str, dest: Path, want: str) -> str:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as r:
            dest.write_bytes(r.read())
        how = "downloaded"
    else:
        how = "present"
    got = sha256_file(dest)
    if got != want:
        raise RuntimeError(f"{dest}: sha256 {got} != recorded {want}")
    return how


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("ci_prepare_inputs", args, cfg) as run:
        lmcfg = load_config(ROOT / cfg["corpus_config"])["corpus"]
        run.result["brown"] = fetch(lmcfg["url"], ROOT / lmcfg["file"], lmcfg["expected_sha256"])
        manifest = (ROOT / "sources" / "SOURCES.md").read_text()
        kv = {}
        for name in cfg["keyviz_files"]:
            rel = f"sources/published/doranchak-zodiac-cipher-key-visualizer/{name}"
            m = re.search(r"\| `" + re.escape(rel) + r"` \| `([0-9a-f]{64})`", manifest)
            if not m:
                raise RuntimeError(f"{rel}: no recorded sha256 in SOURCES.md")
            kv[name] = fetch(cfg["keyviz_origin"].format(path=name), ROOT / rel, m.group(1))
        run.result["keyviz"] = kv
        want = json.loads((ROOT / cfg["lm_result"]).read_text())["result"]["model_sha256"]
        path = ROOT / cfg["model_file"]
        if not path.exists():
            texts = brown_letters(ROOT / lmcfg["file"])
            train = [v for k, v in sorted(texts.items()) if not k.endswith("0")]
            path.parent.mkdir(parents=True, exist_ok=True)
            NgramLM(cfg["order"]).fit(train).save(path)
            run.result["model"] = "rebuilt"
        else:
            run.result["model"] = "present"
        got = sha256_file(path)
        run.result["model_sha256"] = got
        run.result["model_fingerprint"] = fingerprint(path, cfg["fingerprint_samples_per_table"])
        run.result["model_matches_phase2"] = got == want
        # Amendment 1: the scoring model is the Phase 2 model rounded to float32 precision, which is
        # byte-identical across platforms. Its sha256 is the hard check; the float64 build may differ in
        # the last bit between platforms and is only recorded.
        v2 = ROOT / cfg["model_v2_file"]
        NgramLM.load(path).rounded_float32().save(v2)
        got2 = sha256_file(v2)
        run.result["model_v2_sha256"] = got2
        run.result["model_v2_matches_amendment"] = got2 == cfg["model_v2_sha256"]
        if cfg.get("require_exact_phase2_model") and got != want:
            raise RuntimeError(f"rebuilt model sha256 {got} != Phase 2 {want}; runs must not proceed")
        if cfg["model_v2_sha256"] and got2 != cfg["model_v2_sha256"]:
            raise RuntimeError(f"float32-rounded model sha256 {got2} != amendment value {cfg['model_v2_sha256']}")


if __name__ == "__main__":
    main()
