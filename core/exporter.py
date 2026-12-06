"""
Report Generator & Exporter.
Wraps engines/results.py and engines/report.py to provide safe CSV, JSON,
and PDF export without breaking when optional speedup/parallel charts are absent.
"""
import datetime
import os
import platform
import tempfile
from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt
import psutil

from engines import report as legacy_report
from engines import results as R


class ReportGenerator:
    """Exports experiment results to CSV, JSON, and formatted PDF reports."""

    @staticmethod
    def export_csv(results: List[Dict[str, Any]], path: str) -> str:
        if not results:
            raise ValueError("No results available to export.")
        return R.export_results_csv(results, filename=path)

    @staticmethod
    def export_json(results: List[Dict[str, Any]], path: str) -> str:
        if not results:
            raise ValueError("No results available to export.")
        return legacy_report.export_json(results, path)

    @staticmethod
    def export_pdf(
        path: str,
        results: List[Dict[str, Any]],
        config: Optional[Dict[str, Any]] = None,
    ) -> str:
        if not results:
            raise ValueError("No results available to generate a PDF report.")

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            Image,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )

        # Ensure performance/correctness fields are computed before summarizing
        R.analyze_results(results)
        rows = R.summarize(results)
        st = getSampleStyleSheet()
        tmp = tempfile.mkdtemp(prefix="distro_pdf_")
        first = results[0]
        ok = [r for r in results if r.get("status") == "ok"]

        story = [
            Paragraph("Distributed Computing Management System Report", st["Title"]),
            Paragraph(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), st["Normal"]),
            Spacer(1, 10),
            Paragraph("Experiment Setup", st["Heading2"]),
        ]

        cfg = dict(config or {})
        info = [
            f"Algorithms: {', '.join(sorted({r.get('algorithm', '?') for r in results}))}",
            f"Dataset: {first.get('dataset', {})}",
            f"Parameters: { {k: v for k, v in (first.get('params') or {}).items() if k in ('k', 'max_iter', 'tol', 'n_chunks', 'n_tasks', 'startup_time', 'imbalance_ratio')} }",
            (
                f"Chunk size: {cfg.get('chunk_size', first.get('chunk_size') or (first.get('params') or {}).get('chunk_size_used'))}, "
                f"Scheduling: {cfg.get('scheduling', first.get('scheduling'))}, "
                f"Load Balanced: {cfg.get('load_balanced', first.get('load_balanced'))}, "
                f"Seed: {first.get('seed')}"
            ),
            (
                f"Machine: {platform.platform()}, {psutil.cpu_count(logical=False) or '?'} physical / "
                f"{psutil.cpu_count()} logical cores, "
                f"{psutil.virtual_memory().total / 1024 ** 3:.1f} GB RAM"
            ),
            f"Runs: {len(results)} ({len(ok)} succeeded)",
        ]
        for line in info:
            story.append(
                Paragraph(line.replace("&", "&amp;").replace("<", "&lt;"), st["Normal"])
            )

        story.append(Spacer(1, 10))
        story.append(Paragraph("Results Summary", st["Heading2"]))

        if rows:
            data = [[h for _, h in legacy_report.TABLE_COLS]]
            for r in rows:
                data.append([
                    "" if r.get(c) is None
                    else ("yes" if r.get(c) is True else "no" if r.get(c) is False else str(r.get(c)))
                    for c, _ in legacy_report.TABLE_COLS
                ])
            tbl = Table(data, repeatRows=1)
            tbl.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10203a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef3fa")]),
                ])
            )
            story += [tbl, Spacer(1, 8), Paragraph(legacy_report.analysis_text(rows), st["Normal"])]
        else:
            story.append(Paragraph("No completed runs to tabulate.", st["Normal"]))

        # Final algorithm output section
        if ok:
            story.append(Spacer(1, 8))
            story.append(Paragraph("Final Algorithm Outputs", st["Heading2"]))
            for r in ok[:6]:
                stats_summary = {
                    k: (f"{len(v)} centers" if k == "centers" and isinstance(v, list) else v)
                    for k, v in (r.get("stats") or {}).items()
                }
                story.append(
                    Paragraph(
                        f"{r.get('algorithm')} [{r.get('execution_mode')}, {r.get('workers')}w]: {stats_summary}",
                        st["Normal"],
                    )
                )

        # Charts (safely skip individual charts if insufficient data)
        chart_paths: List[str] = []
        if ok:
            try:
                p_time = os.path.join(tmp, "time.png")
                R.plot_time(results, p_time)
                chart_paths.append(p_time)
            except Exception:
                pass

            if any(r.get("performance", {}).get("speedup") is not None for r in ok):
                try:
                    fig = R.plot_speedup(results)
                    p_spd = os.path.join(tmp, "speedup.png")
                    fig.savefig(p_spd, dpi=150, bbox_inches="tight")
                    plt.close(fig)
                    chart_paths.append(p_spd)
                except Exception:
                    pass

            if any(
                r.get("execution_mode") != "sequential"
                and r.get("performance", {}).get("efficiency") is not None
                for r in ok
            ):
                try:
                    fig = R.plot_efficiency(results)
                    p_eff = os.path.join(tmp, "efficiency.png")
                    fig.savefig(p_eff, dpi=150, bbox_inches="tight")
                    plt.close(fig)
                    chart_paths.append(p_eff)
                except Exception:
                    pass

            par = [r for r in ok if r.get("execution_mode") != "sequential"]
            target = max(par, key=lambda r: (r.get("workers", 1), r.get("execution_mode", ""))) if par else ok[0]
            try:
                p_gantt = os.path.join(tmp, "gantt.png")
                R.plot_gantt(target, p_gantt)
                chart_paths.append(p_gantt)
            except Exception:
                pass
            try:
                p_bal = os.path.join(tmp, "balance.png")
                R.plot_worker_times(target, p_bal)
                chart_paths.append(p_bal)
            except Exception:
                pass

        if chart_paths:
            story.append(Spacer(1, 8))
            story.append(Paragraph("Performance Charts", st["Heading2"]))
            for p in chart_paths:
                height_ratio = 0.5 if "gantt" in p else 0.62
                story.append(Image(p, width=15 * cm, height=15 * cm * height_ratio))
                story.append(Spacer(1, 6))

        faults = [
            (r, e)
            for r in results
            for e in r.get("events", [])
            if e.get("type") in ("worker_killed", "worker_lost", "worker_joined", "task_rescheduled", "task_failed")
        ]
        if faults:
            story.append(Paragraph("Fault Tolerance & Failure Events", st["Heading2"]))
            for r, e in faults[:30]:
                story.append(
                    Paragraph(
                        f"{r.get('execution_mode')} / {r.get('workers')}w / rep {r.get('repetition')}: "
                        f"t={e.get('t')}s {e.get('type')} {e.get('worker_id', '')} "
                        f"{('task=' + str(e['task_id'])) if 'task_id' in e else ''}",
                        st["Normal"],
                    )
                )

        SimpleDocTemplate(
            path,
            pagesize=A4,
            leftMargin=1.5 * cm,
            rightMargin=1.5 * cm,
            topMargin=1.5 * cm,
            bottomMargin=1.5 * cm,
        ).build(story)
        return path
