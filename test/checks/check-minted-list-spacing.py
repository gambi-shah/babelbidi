#!/usr/bin/env python3
"""Compare minted spacing inside lists with and without BabelBidi."""
import os
from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

root = Path(__file__).resolve().parents[2]
env = os.environ.copy()
env["TEXINPUTS"] = ".:" + str(root) + ":" + env.get("TEXINPUTS", "")

document = r"""\documentclass{article}
\usepackage[paperheight=550mm]{geometry}
\usepackage{xcolor}
LOADS
\babelprovide[main,import]{persian}
\babelfont[persian]{tt}{DejaVu Sans}
\babelfont[english]{tt}{DejaVu Sans}
\definecolor{CodeTint}{RGB}{200,220,230}
\definecolor{RuleTint}{RGB}{180,0,180}
\setminted{fontsize=\small,frame=single,framesep=1.6mm,bgcolor=CodeTint,rulecolor=\color{RuleTint}}
\begin{document}
\edef\SavedContext{\languagename/\csname bbl@thetextdir\endcsname/\csname bbl@thepardir\endcsname}
\def\CheckContext{%
  \edef\CurrentContext{\languagename/\csname bbl@thetextdir\endcsname/\csname bbl@thepardir\endcsname}%
  \ifx\SavedContext\CurrentContext\else
    \errmessage{Minted leaked the surrounding language or direction}%
  \fi}
\begin{enumerate}
\item PLAINONE
\item PLAINTWO
\end{enumerate}
\begin{enumerate}
\item FIRSTITEM
\begin{minted}{text}
FIRSTCODE
\end{minted}
\CheckContext
\item SECONDITEM
\begin{minted}{text}
SECONDCODE
\end{minted}
\CheckContext
\end{enumerate}
ENDTEXT
\begin{minted}{text}
OUTSIDECODE
\end{minted}
\CheckContext
AFTEROUTSIDE
\begin{otherlanguage}{english}
LTRBEFORE
\begin{minted}{text}
LTRCODE
\end{minted}
LTRAFTER
\end{otherlanguage}
\begin{otherlanguage}{persian}
RTLBEFORE
\begin{minted}{text}
RTLCODE
\end{minted}
RTLAFTER
\end{otherlanguage}
\begin{otherlanguage}{english}
\begin{minipage}{\linewidth}
MINILTRBEFORE
\begin{minted}{text}
MINILTRCODE
\end{minted}
MINILTRAFTER
\end{minipage}
\end{otherlanguage}
\begin{otherlanguage}{persian}
\begin{minipage}{\linewidth}
MINIRTLBEFORE
\begin{minted}{text}
MINIRTLCODE
\end{minted}
MINIRTLAFTER
\end{minipage}
\end{otherlanguage}
\begin{otherlanguage}{english}
\begin{minipage}{\linewidth}
\begin{otherlanguage}{persian}
SWITCHBEFORE
\begin{minted}{text}
SWITCHCODE
\end{minted}
SWITCHAFTER
\end{otherlanguage}
\end{minipage}
\end{otherlanguage}
\begin{otherlanguage}{persian}
\begin{enumerate}
\item EXPLICITBEFORE
\begin{minted}RTLSETTING{text}
EXPLICITCODE سلام جهان
\end{minted}
\item EXPLICITAFTER
\end{enumerate}
\end{otherlanguage}
\begin{otherlanguage}{english}
EXPLICITENGBEFORE
\begin{minted}RTLSETTING{text}
EXPLICITENGLISH
\end{minted}
EXPLICITENGAFTER
\end{otherlanguage}
\begin{otherlanguage}{persian}
INPUTBEFORE
\inputmintedRTLSETTING{text}{code.txt}
INPUTAFTER
\end{otherlanguage}
\end{document}
"""

with tempfile.TemporaryDirectory(prefix="babelbidi-minted-list-") as temporary:
    for engine, option, main in ((engine, option, main) for engine in ("lualatex", "xelatex")
                                for option in (None, "0pt", "18pt") for main in ("persian", "english")):
        positions = {}
        for variant, packages in (("babel", r"\usepackage{minted}\usepackage{babel}"),
                                  ("minted-first", r"\usepackage{minted}\usepackage[english,persian]{babelbidi}"),
                                  ("babelbidi-first", r"\usepackage[english,persian]{babelbidi}\usepackage{minted}")):
            directory = Path(temporary) / engine / main / (option or "default") / variant
            directory.mkdir(parents=True)
            (directory / "_minted").mkdir()
            (directory / "test.aux").touch()
            (directory / "code.txt").write_text("INPUTCODE\n", encoding="utf-8")
            source = document.replace("LOADS", packages)
            source = source.replace("RTLSETTING", "" if variant == "babel" else "[textdir=rtl,textlang=persian]")
            if main == "english":
                source = source.replace(r"\babelprovide[main,import]{persian}",
                                        r"\babelprovide[import]{persian}\babelprovide[main,import]{english}")
            if option is not None:
                source = source.replace("bgcolor=CodeTint}", "bgcolor=CodeTint,vspace=" + option + "}")
            (directory / "test.tex").write_text(source, encoding="utf-8")
            for _ in range(2):
                result = subprocess.run([engine, "-shell-escape", "-interaction=nonstopmode",
                                         "-halt-on-error", "test.tex"], cwd=directory,
                                        env=env, text=True, capture_output=True)
                assert result.returncode == 0, result.stdout
            output = subprocess.check_output(["pdftotext", "-bbox", "test.pdf", "-"],
                                             cwd=directory, text=True)
            words = {word.text: (float(word.attrib["xMin"]), float(word.attrib["yMin"]))
                     for word in ET.fromstring(output).findall(".//{*}word")}
            labels = ("PLAINONE", "PLAINTWO", "FIRSTITEM", "FIRSTCODE", "SECONDITEM", "SECONDCODE", "ENDTEXT",
                      "OUTSIDECODE", "AFTEROUTSIDE", "LTRBEFORE", "LTRCODE", "LTRAFTER",
                      "RTLBEFORE", "RTLCODE", "RTLAFTER", "MINILTRBEFORE", "MINILTRCODE", "MINILTRAFTER",
                      "MINIRTLBEFORE", "MINIRTLCODE", "MINIRTLAFTER", "SWITCHBEFORE", "SWITCHCODE", "SWITCHAFTER",
                      "EXPLICITBEFORE", "EXPLICITCODE", "EXPLICITAFTER", "EXPLICITENGBEFORE", "EXPLICITENGLISH", "EXPLICITENGAFTER",
                      "INPUTBEFORE", "INPUTCODE", "INPUTAFTER")
            assert all(label in words for label in labels), (engine, variant, words)
            positions[variant] = words
            if variant == "babel":
                continue
            code_y = words["EXPLICITCODE"][1]
            rtl_words = []
            for word in ET.fromstring(output).findall(".//{*}word"):
                if word.text and abs(float(word.attrib["yMin"]) - code_y) < 2:
                    normalized = unicodedata.normalize("NFKC", word.text)
                    rtl_words.append((set(normalized), float(word.attrib["xMin"])))
            salaam = [x for chars, x in rtl_words if "س" in chars]
            jahan = [x for chars, x in rtl_words if "ج" in chars]
            assert len(salaam) == len(jahan) == 1 and salaam[0] > jahan[0], (engine, variant, rtl_words)
            png = subprocess.check_output(["pdftoppm", "-f", "1", "-l", "1", "-r", "72",
                                           "-png", "-singlefile", "test.pdf"], cwd=directory)
            image = Image.open(BytesIO(png)).convert("RGB")
            for label in ("FIRSTCODE", "SECONDCODE", "OUTSIDECODE", "LTRCODE", "RTLCODE", "MINILTRCODE", "MINIRTLCODE", "SWITCHCODE", "EXPLICITCODE", "EXPLICITENGLISH", "INPUTCODE"):
                xpos, ypos = words[label]
                rows = range(max(0, round(ypos) - 2), min(image.height, round(ypos) + 9))
                background = [x for x in range(image.width) for row in rows
                              if image.getpixel((x, row)) == (200, 220, 230)]
                assert background, (engine, variant, label, "missing background")
                left, right = min(background), max(background)
                assert 30 < left <= xpos + 6 < right < image.width - 30, (engine, variant, label, left, xpos, right)
                assert right - left > 200, (engine, variant, label, left, right)
                rule = []
                for row in range(max(0, round(ypos) - 12), min(image.height, round(ypos) + 22)):
                    for column in range(max(0, left - 5), min(image.width, right + 6)):
                        red, green, blue = image.getpixel((column, row))
                        if red > green + 40 and blue > green + 40:
                            rule.append((column, row))
                assert rule, (engine, variant, label, "missing frame")
                assert abs(min(x for x, _ in rule) - left) <= 6, (engine, variant, label, "frame left")
                assert abs(max(x for x, _ in rule) - right) <= 6, (engine, variant, label, "frame right", left, right, min(x for x, _ in rule), max(x for x, _ in rule))
                assert min(y for _, y in rule) < ypos and max(y for _, y in rule) > ypos + 5, (engine, variant, label, "frame top/bottom")
                horizontal = {row: sum(1 for _, rule_row in rule if rule_row == row)
                              for _, row in rule}
                assert any(row < ypos and count > (right - left) * .8
                           for row, count in horizontal.items()), (engine, variant, label, "incomplete top frame")
                assert any(row > ypos + 5 and count > (right - left) * .8
                           for row, count in horizontal.items()), (engine, variant, label, "incomplete bottom frame")
        for before, after in (("FIRSTITEM", "FIRSTCODE"), ("FIRSTCODE", "SECONDITEM"),
                              ("SECONDITEM", "SECONDCODE"), ("SECONDCODE", "ENDTEXT"),
                              ("ENDTEXT", "OUTSIDECODE"), ("OUTSIDECODE", "AFTEROUTSIDE"),
                              ("LTRBEFORE", "LTRCODE"), ("LTRCODE", "LTRAFTER"),
                              ("RTLBEFORE", "RTLCODE"), ("RTLCODE", "RTLAFTER"),
                              ("MINILTRBEFORE", "MINILTRCODE"), ("MINILTRCODE", "MINILTRAFTER"),
                              ("MINIRTLBEFORE", "MINIRTLCODE"), ("MINIRTLCODE", "MINIRTLAFTER"),
                              ("SWITCHBEFORE", "SWITCHCODE"), ("SWITCHCODE", "SWITCHAFTER"),
                              ("EXPLICITBEFORE", "EXPLICITCODE"), ("EXPLICITCODE", "EXPLICITAFTER"),
                              ("EXPLICITENGBEFORE", "EXPLICITENGLISH"), ("EXPLICITENGLISH", "EXPLICITENGAFTER"),
                              ("INPUTBEFORE", "INPUTCODE"), ("INPUTCODE", "INPUTAFTER")):
            gaps = {variant: words[after][1] - words[before][1]
                    for variant, words in positions.items()}
            for variant in ("minted-first", "babelbidi-first"):
                assert abs(gaps["babel"] - gaps[variant]) < 0.15, (engine, main, option, before, after, gaps, positions)
        print(f"{engine}, {main}, vspace={option or 'default'}: frame and vertical spacing OK")

    for engine in ("lualatex", "xelatex"):
        directory = Path(temporary) / engine / "multipage"
        directory.mkdir(parents=True)
        (directory / "_minted").mkdir()
        (directory / "test.aux").touch()
        lines = ["BEGINLISTING"] + [f"LINE{number:03d}" for number in range(90)] + ["ENDLISTING"]
        external = ["BEGININPUT"] + [f"ITEM{number:03d}" for number in range(90)] + ["ENDINPUT"]
        (directory / "code.txt").write_text("\n".join(external) + "\n", encoding="utf-8")
        source = r"""\documentclass{article}
\usepackage[paperheight=150mm]{geometry}
\usepackage[english,persian]{babelbidi}
\usepackage{minted}
\babelprovide[main,import]{persian}
\setminted{frame=single,breaklines=true}
\begin{document}
\begin{minted}[textlang=persian,textdir=rtl]{text}
""" + "\n".join(lines) + r"""
\end{minted}
\inputminted[textlang=persian,textdir=rtl]{text}{code.txt}
\end{document}
"""
        (directory / "test.tex").write_text(source, encoding="utf-8")
        for _ in range(2):
            result = subprocess.run([engine, "-shell-escape", "-interaction=nonstopmode",
                                     "-halt-on-error", "test.tex"], cwd=directory,
                                    env=env, text=True, capture_output=True)
            assert result.returncode == 0, result.stdout
        pages = subprocess.check_output(["pdftotext", "-layout", "test.pdf", "-"],
                                        cwd=directory, text=True).split("\f")
        for first, last in (("BEGINLISTING", "ENDLISTING"), ("BEGININPUT", "ENDINPUT")):
            first_pages = [index for index, page in enumerate(pages) if first in page]
            last_pages = [index for index, page in enumerate(pages) if last in page]
            assert len(first_pages) == len(last_pages) == 1 and first_pages[0] < last_pages[0], (engine, first, last, first_pages, last_pages)
        print(f"{engine}: RTL minted and inputminted break across pages")
