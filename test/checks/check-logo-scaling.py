#!/usr/bin/env python3
import os
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
logos = ("LuaTeX", "LuaLaTeX", "XeTeX", "XeLaTeX", "pdfTeX", "pdfLaTeX")
sizes = (10, 10.95, 20, 40)
pattern = re.compile(r"BBDLOGO:([^:]+):([0-9.]+):([0-9.]+)pt:([0-9.]+)pt:([0-9.]+)pt")

for engine in ("pdflatex", "xelatex", "lualatex"):
    for style in ("auto", "simple"):
        lines = [
            r"\documentclass{article}",
            r"\usepackage[T1]{fontenc}",
            r"\usepackage{lmodern}",
            r"\usepackage{graphicx}",
            rf"\usepackage[style={style}]{{babelbidi-logos}}",
            r"\begin{document}",
        ]
        for logo in logos:
            for size in sizes:
                lines.append(
                    rf"{{\fontsize{{{size}}}{{{size}}}\selectfont"
                    rf"\setbox0=\hbox{{\{logo}}}"
                    rf"\typeout{{BBDLOGO:{logo}:{size}:\the\wd0:\the\ht0:\the\dp0}}}}"
                )
        lines.append(r"\end{document}")
        with tempfile.TemporaryDirectory(prefix="babelbidi-logos-") as temp:
            directory = Path(temp)
            (directory / "scaling.tex").write_text("\n".join(lines), encoding="utf-8")
            env = os.environ.copy()
            env["TEXINPUTS"] = f".:{root}:" + env.get("TEXINPUTS", "")
            result = subprocess.run(
                [engine, "-halt-on-error", "-interaction=nonstopmode", "scaling.tex"],
                cwd=directory, env=env, capture_output=True, text=True,
            )
            if result.returncode:
                raise RuntimeError(f"{engine} {style} failed:\n{result.stdout}")
            measurements = {
                (name, float(size)): tuple(map(float, (width, height, depth)))
                for name, size, width, height, depth in pattern.findall(result.stdout)
            }
            assert len(measurements) == len(logos) * len(sizes), (engine, style, measurements)
            for logo in logos:
                base = measurements[logo, 10]
                for size in sizes[1:]:
                    actual = measurements[logo, size]
                    for dimension, reference in zip(actual, base):
                        expected = reference * size / 10
                        assert abs(dimension - expected) < max(0.08, expected * 0.12), (
                            engine, style, logo, size, base, actual
                        )
        print(f"{engine} {style}: logo dimensions scale consistently")
