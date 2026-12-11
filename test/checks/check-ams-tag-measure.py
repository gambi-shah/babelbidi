#!/usr/bin/env python3
"""Check AMS equation tag measurements and physical placement in RTL boxes."""

import os
from pathlib import Path
import subprocess
import tempfile
from itertools import product
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
source = root / "test/checks/ams-tag-measure.tex"
env = os.environ.copy()
env["TEXINPUTS"] = f".:{root}:" + env.get("TEXINPUTS", "")

with tempfile.TemporaryDirectory(prefix="babelbidi-ams-tags-") as temporary:
    for engine in ("lualatex", "xelatex"):
        for late, left in product((False, True), repeat=2):
            work = Path(temporary) / f"{engine}-{late}-{left}"
            work.mkdir()
            input_text = (r"\def\LateAMS{1}" if late else "")
            input_text += (r"\def\LeftTags{1}" if left else "") + rf"\input{{{source}}}"
            for _ in range(2):
                result = subprocess.run(
                    [engine, "-interaction=nonstopmode", "-halt-on-error", "-jobname=case", input_text],
                    cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True,
                )
                if result.returncode:
                    raise RuntimeError(f"{engine}, late={late}, left={left}:\n{result.stdout[-6000:]}")
            xml = subprocess.check_output(
                ["pdftotext", "-bbox", str(work / "case.pdf"), "-"], text=True
            )
            words = ET.fromstring(xml).findall(".//{*}word")
            math = next(word for word in words if "MATHMARKER" in (word.text or ""))
            tag = next(word for word in words if "TAGMARKER" in (word.text or ""))
            mx1, mx2 = float(math.attrib["xMin"]), float(math.attrib["xMax"])
            tx1, tx2 = float(tag.attrib["xMin"]), float(tag.attrib["xMax"])
            my1 = float(math.attrib["yMin"])
            ty1 = float(tag.attrib["yMin"])
            assert mx2 <= tx1 or tx2 <= mx1 or abs(my1 - ty1) > 8, (engine, late, left)
            print(f"{engine}, amsmath {'after' if late else 'before'}, leqno={left}: OK")
