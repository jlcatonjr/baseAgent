"""PDF Compilation Engines (`HTML -> LaTeX -> PDF` and optional headless Chrome `HTML -> PDF`)."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from .html_codec import html_to_ir
from .ir import validate_html_no_hardcoded_assets
from .latex_codec import ir_to_latex

CHROME_MAC_PATH = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def build_pdf_from_latex(
    tex_path: Path,
    output_pdf: Path,
    *,
    engine: str = "xelatex",
) -> Path:
    """Compile a LaTeX manuscript (whose `\\input` assets live next to `tex_path`) into `output_pdf`."""
    tex_path = tex_path.resolve()
    output_pdf = output_pdf.resolve()
    if not shutil.which(engine):
        raise RuntimeError(f"LaTeX engine {engine!r} is not available on PATH.")

    workdir = tex_path.parent
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        cmd = [
            engine,
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={tmp_dir}",
            tex_path.name,
        ]
        for pass_num in (1, 2):
            proc = subprocess.run(
                cmd,
                cwd=workdir,
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                log_tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-45:])
                raise RuntimeError(
                    f"{engine} failed on pass {pass_num} (exit {proc.returncode}):\n{log_tail}"
                )

        built_pdf = tmp_dir / f"{tex_path.stem}.pdf"
        if not built_pdf.exists():
            raise RuntimeError(f"Expected PDF {built_pdf} was not produced by {engine}.")
        output_pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(built_pdf, output_pdf)
    return output_pdf


def build_pdf_from_html_via_chrome(html_path: Path, output_pdf: Path) -> Path:
    """Render an HTML manuscript directly to PDF via headless Google Chrome after external assets load."""
    html_path = html_path.resolve()
    output_pdf = output_pdf.resolve()
    validate_html_no_hardcoded_assets(html_path.read_text(encoding="utf-8"))

    chrome_bin = str(CHROME_MAC_PATH) if CHROME_MAC_PATH.exists() else shutil.which("google-chrome")
    if not chrome_bin:
        raise RuntimeError("Google Chrome binary not found for direct HTML -> PDF rendering.")

    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as user_data_dir:
        cmd = [
            chrome_bin,
            "--headless",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={user_data_dir}",
            "--no-pdf-header-footer",
            "--virtual-time-budget=4000",
            f"--print-to-pdf={output_pdf}",
            html_path.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not output_pdf.exists():
            raise RuntimeError(
                f"Headless Chrome PDF build failed (exit {proc.returncode}): {proc.stderr[-600:]}"
            )
    return output_pdf


def build_pdf_from_html(
    html_path: Path,
    output_pdf: Path,
    *,
    via: str = "latex",
    tex_out: Path | None = None,
    latex_engine: str = "xelatex",
) -> Path:
    """Output a PDF starting from the HTML manuscript.

    * `via='latex'` (canonical): parses `html_path` -> Document IR -> emits `.tex` -> compiles via `xelatex`.
    * `via='chrome'` (optional): renders `html_path` directly via headless Chrome print-to-PDF.
    """
    html_path = html_path.resolve()
    output_pdf = output_pdf.resolve()
    if via == "chrome":
        return build_pdf_from_html_via_chrome(html_path, output_pdf)
    if via != "latex":
        raise ValueError(f"Unsupported PDF build mode {via!r}; expected 'latex' or 'chrome'.")

    doc = html_to_ir(html_path.read_text(encoding="utf-8"))
    target_tex = (tex_out or html_path.with_suffix(".tex")).resolve()
    target_tex.parent.mkdir(parents=True, exist_ok=True)
    target_tex.write_text(ir_to_latex(doc), encoding="utf-8")
    return build_pdf_from_latex(target_tex, output_pdf, engine=latex_engine)
