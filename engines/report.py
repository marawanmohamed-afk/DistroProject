"""Exports: CSV / JSON of the results and a PDF report (reportlab)."""
import csv
import datetime
import json
import os
import platform
import tempfile

import psutil

from engines import results as R

TABLE_COLS = [("mode", "Mode"), ("workers", "Workers"), ("scheduling", "Sched."),
              ("load_balanced", "LB"), ("ok_runs", "OK runs"), ("time", "Time (s)"),
              ("speedup", "Speedup"), ("efficiency", "Effic."), ("peak_mem_mb", "Peak MB"),
              ("cpu_avg", "CPU %"), ("correct", "Correct")]


def export_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[c for c, _ in TABLE_COLS], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


def export_json(results, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
    return path


def analysis_text(rows):
    """A few auto-generated sentences for the report."""
    par = [r for r in rows if r["mode"] != "sequential" and r["speedup"] is not None]
    if not par:
        return "No parallel run finished, so no speedup could be computed."
    best = max(par, key=lambda r: r["speedup"])
    out = [f"Best speedup: {best['speedup']:.2f}x with {best['workers']} worker(s) in "
           f"{best['mode']} mode (efficiency {best['efficiency']:.2f})."]
    for mode in sorted({r["mode"] for r in par}):
        rs = sorted((r for r in par if r["mode"] == mode), key=lambda r: r["workers"])
        if len(rs) > 1 and rs[-1]["efficiency"] < 0.7:
            out.append(f"{mode}: efficiency falls to {rs[-1]['efficiency']:.2f} at "
                       f"{rs[-1]['workers']} workers (start-up, communication and "
                       f"synchronisation overhead; small data sets amplify this).")
    out.append("All runs matched the sequential result and the reference."
               if all(r["correct"] for r in rows if r["ok_runs"])
               else "WARNING: at least one configuration failed a correctness check.")
    return " ".join(out)


def build_pdf(path, results, config=None):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate, Spacer, Table,
                                    TableStyle)

    rows = R.summarize(results)
    st = getSampleStyleSheet()
    tmp = tempfile.mkdtemp(prefix="distro_report_")
    first = results[0] if results else {}
    ok = [r for r in results if r["status"] == "ok"]
    story = [Paragraph("Distributed Computing Benchmark Report", st["Title"]),
             Paragraph(datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), st["Normal"]),
             Spacer(1, 10), Paragraph("Setup", st["Heading2"])]

    cfg = dict(config or {})
    info = [f"Algorithm: {first.get('algorithm', '?')}",
            f"Dataset: {first.get('dataset', {})}",
            f"Parameters: {first.get('params', {}) and {k: v for k, v in first['params'].items() if k in ('k', 'max_iter', 'tol', 'n_chunks', 'n_tasks')}}",
            f"Chunk size: {cfg.get('chunk_size', first.get('params', {}).get('chunk_size_used'))}, "
            f"scheduling: {cfg.get('scheduling')}, load balanced: {cfg.get('load_balanced')}, "
            f"seed: {first.get('seed')}, repetitions: {cfg.get('repetitions')}",
            f"Machine: {platform.platform()}, {psutil.cpu_count(logical=False) or '?'} physical / "
            f"{psutil.cpu_count()} logical cores, "
            f"{psutil.virtual_memory().total / 1024 ** 3:.1f} GB RAM",
            f"Runs: {len(results)} ({len(ok)} finished ok)"]
    story += [Paragraph(t.replace("&", "&amp;").replace("<", "&lt;"), st["Normal"]) for t in info]

    story += [Spacer(1, 10), Paragraph("Results (median of repetitions)", st["Heading2"])]
    data = [[h for _, h in TABLE_COLS]]
    for r in rows:
        data.append(["" if r[c] is None else ("yes" if r[c] is True else "no" if r[c] is False
                                              else r[c]) for c, _ in TABLE_COLS])
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b3a55")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                            [colors.white, colors.HexColor("#f2f4f8")])]))
    story += [t, Spacer(1, 8), Paragraph(analysis_text(rows), st["Normal"])]

    story.append(Paragraph("Charts", st["Heading2"]))
    imgs = [R.plot_speedup(rows, os.path.join(tmp, "speedup.png")),
            R.plot_time(rows, os.path.join(tmp, "time.png"))]
    par = [r for r in ok if r["execution_mode"] != "sequential"]
    if par:
        big = max(par, key=lambda r: (r["workers"], r["execution_mode"]))
        imgs += [R.plot_gantt(big, os.path.join(tmp, "gantt.png")),
                 R.plot_worker_times(big, os.path.join(tmp, "balance.png"))]
    for p in imgs:
        story.append(Image(p, width=12 * cm, height=12 * cm * (0.5 if "gantt" in p else 0.667)))
        story.append(Spacer(1, 6))

    faults = [(r, e) for r in results for e in r["events"]
              if e["type"] in ("worker_killed", "worker_lost", "worker_joined",
                               "task_rescheduled")]
    if faults:
        story.append(Paragraph("Fault tolerance events", st["Heading2"]))
        for r, e in faults[:30]:
            story.append(Paragraph(f"{r['execution_mode']} / {r['workers']}w / rep "
                                   f"{r['repetition']}: t={e['t']} {e['type']} "
                                   f"{e.get('worker_id', '')}", st["Normal"]))
    SimpleDocTemplate(path, pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                      topMargin=1.5 * cm, bottomMargin=1.5 * cm).build(story)
    return path
