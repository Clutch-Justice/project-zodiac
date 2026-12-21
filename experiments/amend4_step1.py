"""Amendment 4, step 1 (configs/prereg/amendment4_radians.yaml). Modes: model | gate.

model: build the order-5 model over 36 symbols (letters + digits) from the Brown training split, same Witten-Bell
       smoothing as Phase 2, tables stored as float32; record its sha256, held-out cross-entropy and digit share.
gate:  solver gate on enciphered held-out Brown text only, matched to the canonical Z32 variant's length and
       distinct-symbol count (no Z32 solve). Per configuration: share of replicates whose best score >= the true
       plaintext's score (threshold 0.90, as Phase 5), plus exact-recovery and crib-position rates (descriptive).

Every replicate has its own generator seeded by (seed, configuration index, replicate index).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import amend4 as A4  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args, sha256_file  # noqa: E402


def model_mode(run, cfg):
    t0 = time.process_time()
    lm = A4.build_model36(cfg["order"])
    A4.MODEL36_FILE.parent.mkdir(parents=True, exist_ok=True)
    lm.save(A4.MODEL36_FILE)
    R = run.result
    R["model_file"] = str(A4.MODEL36_FILE.relative_to(ROOT))
    R["model_sha256"] = sha256_file(A4.MODEL36_FILE)
    if cfg.get("expected_sha256") and R["model_sha256"] != cfg["expected_sha256"]:  # CI rebuild must match step 1
        raise RuntimeError(f"rebuilt 36-symbol model sha256 {R['model_sha256']} != {cfg['expected_sha256']}")
    R["alphabet"] = lm.alphabet
    R["order"] = lm.order
    R["table_dtype"] = str(lm.tables[-1].dtype)
    train, held = A4.brown36_split()
    tl = "".join(train.values())
    R["train_symbols"] = len(tl)
    R["train_digit_share"] = sum(ch.isdigit() for ch in tl) / len(tl)
    hl = sum(len(v) for v in held.values())
    R["heldout_symbols"] = hl
    R["heldout_bits_per_symbol"] = -sum(lm.score_str(v) for v in held.values()) / hl * np.log2(10)
    R["build_cpu_seconds"] = time.process_time() - t0


def gate_task(t):
    t0 = time.process_time()
    pr = P.load_prereg()
    st = P.solver_settings(pr, "Z32")
    cfgname = t["config"]
    alpha = A4.CONFIGS[cfgname]["alphabet"]
    lm = A4.get_model(alpha, t["model_file"])
    freq = A4.train_freq(alpha)
    out = []
    for r in t["replicates"]:
        rng = np.random.default_rng([t["seed"], t["config_index"], r])
        pos = A4.matched_positive(cfgname, t["N"], t["S"], rng, freq, tuple(t["K_range"]))
        truth = lm.score_str(pos["plaintext"]) / t["N"]
        sol = A4.solve_config(pos["ids"], cfgname, lm, rng, st)
        out.append({"r": r, "ge": bool(sol["s"] >= truth - 1e-9), "exact": sol["pt"] == pos["plaintext"],
                    "pos_ok": (sol["pos"] == pos["crib_position"]) if pos["crib_position"] is not None else None,
                    "s": sol["s"], "truth": truth, "tries": pos["tries"]})
    return {"rows": out, "cpu": time.process_time() - t0}


def gate_mode(run, cfg, args):
    pr = P.load_prereg()
    vid = pr["targets"]["Z32"]["variants"][0]
    ids = P.to_ids(P.load_variants(pr, "Z32")[vid])  # length and distinct count only
    N, S = len(ids), int(ids.max()) + 1
    want36 = cfg["model36_sha256"]
    A4.verify_model36(want36)
    P.verify_model(pr)
    files = {"letters26": str(ROOT / pr["scoring"]["model_file"]), "letters_digits36": str(A4.MODEL36_FILE)}
    names = list(A4.CONFIGS)
    tasks = []
    for ci, name in enumerate(cfg["configs"]):
        for i in range(0, cfg["replicates"], cfg["chunk"]):
            tasks.append({"config": name, "config_index": names.index(name), "seed": args.seed, "N": N, "S": S,
                          "K_range": cfg["K_range"], "model_file": files[A4.CONFIGS[name]["alphabet"]],
                          "replicates": list(range(i, min(i + cfg["chunk"], cfg["replicates"])))})
    t0 = time.monotonic()
    outs = Parallel(n_jobs=cfg["n_jobs"])(delayed(gate_task)(t) for t in tasks)
    wall = time.monotonic() - t0
    by = {}
    for t, o in zip(tasks, outs):
        d = by.setdefault(t["config"], {"rows": [], "cpu": 0.0})
        d["rows"] += o["rows"]
        d["cpu"] += o["cpu"]
    res = {}
    for name, d in by.items():
        rows = sorted(d["rows"], key=lambda x: x["r"])
        ge = float(np.mean([x["ge"] for x in rows]))
        po = [x["pos_ok"] for x in rows if x["pos_ok"] is not None]
        res[name] = {"replicates": len(rows), "best_ge_truth_rate": ge, "passed": ge >= cfg["threshold"],
                     "exact_recovery_rate": float(np.mean([x["exact"] for x in rows])),
                     "crib_position_recovery_rate": float(np.mean(po)) if po else None,
                     "cpu_seconds": d["cpu"], "cpu_seconds_per_solve": d["cpu"] / len(rows),
                     "mean_redraws": float(np.mean([x["tries"] for x in rows]))}
    R = run.result
    R["matched_to"] = {"cipher": "Z32", "variant": vid, "N": N, "S": S, "note": "length and distinct count only"}
    R["solver_settings"] = P.solver_settings(pr, "Z32")
    R["model36_sha256"] = want36
    R["gate_by_config"] = res
    R["threshold"] = cfg["threshold"]
    R["passed"] = all(v["passed"] for v in res.values())
    R["wall_seconds_solving"] = wall
    R["n_jobs"] = cfg["n_jobs"]


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    A4.check_frozen()
    with Run(f"amend4_step1_{cfg['mode']}", args, cfg) as run:
        run.result["amendment4_sha256"] = P.AMENDMENT4[1]
        if cfg["mode"] == "model":
            model_mode(run, cfg)
        elif cfg["mode"] == "gate":
            gate_mode(run, cfg, args)
        else:
            raise ValueError(cfg["mode"])


if __name__ == "__main__":
    main()
