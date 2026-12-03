#!/usr/bin/env python3
"""Native ZERO UI workbench for healthcare-utilization-risk-pipeline (stdlib http.server).

Usage:
    python ui.py --port 8000 --no-browser

Reads the saved CSV/JSON outputs written by pipeline.py and model.py (no retraining).
Optionally evaluates decision thresholds against the saved data/model.joblib and data/test.csv.
"""
import argparse
import csv
import json
import mimetypes
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

# Avoid Windows sandbox registry PermissionError inside mimetypes.
mimetypes.MimeTypes.read_windows_registry = lambda self, strict=True: None

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
UI_DIR = ROOT / "ui"

_MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml; charset=utf-8",
}

_MODEL_LOCK = threading.Lock()
_TEST_PROBA = None
_TEST_Y = None
_TEST_ROWS = None


def _read_csv_rows(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _load_overview() -> dict:
    metrics_path = DATA_DIR / "metrics.json"
    if not metrics_path.is_file():
        raise FileNotFoundError("data/metrics.json not found. Run `python pipeline.py && python model.py` first.")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))

    summary = []
    for r in _read_csv_rows(DATA_DIR / "age_decade_summary.csv"):
        summary.append({
            "age_decade": int(float(r["age_decade"])),
            "n_patients": int(float(r["n_patients"])),
            "pct_elevated_risk": float(r["pct_elevated_risk"]),
            "avg_cholesterol": float(r["avg_cholesterol"]),
            "avg_resting_bp": float(r["avg_resting_bp"]),
        })

    importance = []
    imp_path = DATA_DIR / "feature_importance.csv"
    if imp_path.is_file():
        with imp_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            next(reader, None)
            for row in reader:
                if len(row) >= 2 and row[0]:
                    importance.append({"feature": row[0], "importance": float(row[1])})

    roc = [
        {"fpr": float(r["fpr"]), "tpr": float(r["tpr"])}
        for r in _read_csv_rows(DATA_DIR / "roc_curve.csv")
    ]
    pr = [
        {"precision": float(r["precision"]), "recall": float(r["recall"])}
        for r in _read_csv_rows(DATA_DIR / "pr_curve.csv")
    ]
    pca = [
        {"pc1": float(r["pc1"]), "pc2": float(r["pc2"]), "target": int(float(r["target"]))}
        for r in _read_csv_rows(DATA_DIR / "pca_projection.csv")
    ]

    return {
        "metrics": metrics,
        "summary": summary,
        "importance": importance,
        "roc": roc,
        "pr": pr,
        "pca": pca,
        "model_available": (DATA_DIR / "model.joblib").is_file() and (DATA_DIR / "test.csv").is_file(),
    }


def _to_float(val) -> float:
    s = str(val).strip()
    if s == "True":
        return 1.0
    if s == "False":
        return 0.0
    return float(s)


def _ensure_test_predictions():
    global _TEST_PROBA, _TEST_Y, _TEST_ROWS
    if _TEST_PROBA is not None:
        return _TEST_PROBA, _TEST_Y, _TEST_ROWS
    with _MODEL_LOCK:
        if _TEST_PROBA is None:
            import os
            os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")
            import joblib
            import numpy as np

            clf = joblib.load(DATA_DIR / "model.joblib")
            raw_rows = _read_csv_rows(DATA_DIR / "test.csv")
            feature_cols = [c for c in raw_rows[0].keys() if c != "target"] if raw_rows else []
            X = np.array([[_to_float(r[c]) for c in feature_cols] for r in raw_rows], dtype=float)
            proba = clf.predict_proba(X)[:, 1]
            _TEST_PROBA = [float(x) for x in proba]
            _TEST_Y = [int(float(r["target"])) for r in raw_rows]
            _TEST_ROWS = [
                {
                    "index": i + 1,
                    "age": round(_to_float(row.get("age", 0)), 2),
                    "chol": round(_to_float(row.get("chol", 0)), 2),
                    "trestbps": round(_to_float(row.get("trestbps", 0)), 2),
                    "thalach": round(_to_float(row.get("thalach", 0)), 2),
                    "oldpeak": round(_to_float(row.get("oldpeak", 0)), 2),
                    "actual": int(float(row["target"])),
                    "probability": round(float(proba[i]), 4),
                }
                for i, row in enumerate(raw_rows)
            ]
    return _TEST_PROBA, _TEST_Y, _TEST_ROWS


def _evaluate_threshold(threshold: float) -> dict:
    th = max(0.05, min(0.95, float(threshold)))
    proba, y_true, rows = _ensure_test_predictions()
    tn = fp = fn = tp = 0
    for p, y in zip(proba, y_true):
        pred = 1 if p >= th else 0
        if pred == 1 and y == 1:
            tp += 1
        elif pred == 1 and y == 0:
            fp += 1
        elif pred == 0 and y == 1:
            fn += 1
        else:
            tn += 1
    n = len(y_true) or 1
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    accuracy = (tp + tn) / n
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    flagged = [
        {**r, "predicted": 1 if r["probability"] >= th else 0}
        for r in sorted(rows, key=lambda x: x["probability"], reverse=True)[:15]
    ]
    return {
        "threshold": round(th, 2),
        "n_test": len(y_true),
        "flagged_count": tp + fp,
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "top_patients": flagged,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, code: int, payload: dict):
        self._send(code, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, (UI_DIR / "index.html").read_bytes(), _MIME[".html"])
        elif path == "/app.js":
            self._send(200, (UI_DIR / "app.js").read_bytes(), _MIME[".js"])
        elif path == "/api/health":
            self._send_json(200, {"ok": True, "service": "healthcare-utilization-risk-pipeline"})
        elif path == "/api/overview":
            try:
                self._send_json(200, _load_overview())
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
        else:
            self._send_json(404, {"error": f"not found: {path}"})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception as exc:
            self._send_json(400, {"error": f"invalid JSON: {exc}"})
            return

        if path == "/api/threshold":
            # Bad input is the caller's error (400), not a server fault (500).
            try:
                th = float(payload.get("threshold", 0.5))
                if th != th:  # NaN
                    raise ValueError
            except (TypeError, ValueError):
                self._send_json(400, {"error": "threshold must be a number (clamped to 0.05-0.95)"})
                return
            try:
                res = _evaluate_threshold(th)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
        else:
            self._send_json(404, {"error": f"not found: {path}"})


def main(argv=None):
    ap = argparse.ArgumentParser(description="Cardiac Risk Utilization Workbench (ZERO UI)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}/"
    print(f"Cardiac Risk Utilization Workbench listening on {url}", flush=True)
    if (DATA_DIR / "model.joblib").is_file() and (DATA_DIR / "test.csv").is_file():
        threading.Thread(target=_ensure_test_predictions, daemon=True).start()
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
