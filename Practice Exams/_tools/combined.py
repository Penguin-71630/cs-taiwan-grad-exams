"""Build combined Question + Answer PDFs (題目＋解答合訂本).

Colors are controlled by COLOR_POS and COLOR_NEG (both here, via CLI flags,
and as #let variables in the generated Typst source):
  - COLOR_POS (#068a11): positive multiple-choice answers, True T/F items,
    and written / calculation / Q&A / proof answers.
  - COLOR_NEG (#b31d27): negative-stem multiple-choice answers ("Which ... is/are
    wrong/false/incorrect?"), and False T/F items.

Usage:
  # Build all 8 Tier combined PDFs (計系 1-3, 資演 1-3, 數學 1-2):
  TIKU_FONTS=$HOME/fonts python3 _tools/combined.py --out ~/tiers/combined

  # Build a single topic combined PDF:
  TIKU_FONTS=$HOME/fonts python3 _tools/combined.py --topic SRC_DIR OUT_PDF
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import glob
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from pypdf import PdfWriter
import typst

sys.path.insert(0, os.path.dirname(__file__))
from answers import ADIR, MARKS  # noqa: E402
from build import (  # noqa: E402
    CACHE,
    FIG_RE,
    FONT_DIRS,
    FONTS,
    SCHOOL_ORDER,
    crop_figures,
    md_to_typst,
    normalize_paragraph,
    numbering,
    prepare_image,
    qkey,
    tstr,
)
from plan import unit_order  # noqa: E402
from scoring import page as scoring_page  # noqa: E402

PE = Path(__file__).resolve().parents[1]
REPO = PE.parent
EDIR = PE / "_src" / "_e"

# Configurable colors (also exposed as --color-pos / --color-neg / --color-expl and Typst #let vars)
COLOR_POS = "#068a11"
COLOR_NEG = "#b31d27"
COLOR_EXPL = "#3d4f5f"
QUESTION_GAP = "1.0em"

# Negative-stem patterns for multiple-choice questions asking for wrong/false statements
NEG_STEM_PATTERNS = [
    re.compile(
        r"\b(?:which|what|choose|select|find|identify)\b[^?\n]*"
        r"\b(?:wrong|false|incorrect|not\s+correct|not\s+true|untrue|invalid)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:wrong|false|incorrect|not\s+correct|not\s+true|untrue)\s+"
        r"(?:statement|statements|argument|arguments|option|options|one|answer)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:is|are)\s+(?:an?\s+)?(?:wrong|false|incorrect|not\s+correct|not\s+true|untrue|invalid)\b",
        re.I,
    ),
    re.compile(r"不正確|錯誤|何者為非|何者錯誤|下列何者不正確|哪一個不正確|何者不正確|為非"),
]

LINE_OPT_RE = re.compile(r"^([ \t]*)\(([A-Za-z])\)(\.?[ \t]*)(.*)$")
INLINE_OPT_RE = re.compile(r"(?<![A-Za-z0-9\\])\(([A-Za-z])\)(\.?[ \t]*)")
PURE_MC_RE = re.compile(r"^(?:\([A-Z]\))+(?:\s*\[\?\].*)?$", re.S)
ALT_MC_RE = re.compile(r"^\([A-Z]\).*(?:或|均給分)", re.S)
GROUPED_Q_LINE_RE = re.compile(r"^Q(\d+)\s*:\s*(.+?)\s*\\?$")
SINGLE_TF_RE = re.compile(r"^(True|False|T|F)(?:\s*(?:[\(（:].*|\[\?\].*))?$", re.I | re.S)
MULTI_TF_LINE_RE = re.compile(
    r"^(\([a-zA-Z0-9]+\)|\d+-\d+)\s+(True|False|T|F)(?:\b(.*)$|$)",
    re.I,
)
INLINE_TF_TOKEN_RE = re.compile(
    r"(\([a-zA-Z0-9]+\))\s+(True|False|T|F)\b",
    re.I,
)


def _strip_code_and_md(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\{\.underline\}", r"\1", text)
    text = re.sub(r"[*_`]", "", text)
    return text


def is_negative_stem(stem):
    cleaned = _strip_code_and_md(stem)
    return any(pat.search(cleaned) for pat in NEG_STEM_PATTERNS)


@lru_cache(maxsize=None)
def load_answer_raw(qid):
    """Return (mark_str, main_body_md, note_lines, absent)."""
    path = ADIR / f"{qid}.md"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return "", "", [], True
    lines = text.splitlines()
    marker = re.fullmatch(r"<!-- src: (official|drive|devin) -->", lines[0] if lines else "")
    if not marker:
        raise ValueError(f"{path}: invalid src marker")
    mark = f"【{MARKS[marker.group(1)]}】"
    main_lines = []
    note_lines = []
    for ln in lines[1:]:
        if ln.lstrip().startswith(">"):
            note_lines.append(ln)
        elif ln.strip() or main_lines:
            main_lines.append(ln)
    main = "\n".join(main_lines).strip()
    return mark, main, note_lines, False


@lru_cache(maxsize=None)
def load_explanation_raw(qid):
    """Return optional brief explanation Markdown from _src/_e/<qid>.md."""
    path = EDIR / f"{qid}.md"
    try:
        return path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def _split_trailing_break(text):
    """Separate a trailing Markdown hard line break '\\' from text."""
    stripped = text.rstrip(" \t")
    if stripped.endswith("\\") and not stripped.endswith("\\\\"):
        return stripped[:-1], "\\"
    return text, ""


def _wrap_typst_ans(md_fragment, is_neg):
    typ = md_to_typst(md_fragment).strip()
    fn = "ans-neg" if is_neg else "ans-pos"
    return f"#{fn}[{typ}]"


def _has_upper_options(lines):
    in_code = False
    for ln in lines:
        if ln.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or ln.lstrip().startswith("|"):
            continue
        m = LINE_OPT_RE.match(ln)
        if m and m.group(2).isupper() and m.group(2) in "ABCDEFGH":
            return True
        hits = _find_inline_option_spans(ln)
        if hits and hits[0][3].isupper():
            return True
    return False


def _find_last_option_group_start(lines, has_upper_opts):
    """Return the line index where the final option group ('(A)'/'(a)') starts, or 0."""
    starts = []
    in_code = False
    for idx, ln in enumerate(lines):
        if ln.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or ln.lstrip().startswith("|"):
            continue
        m = LINE_OPT_RE.match(ln)
        if m and m.group(2).upper() == "A" and (not has_upper_opts or m.group(2).isupper()):
            starts.append(idx)
            continue
        if not m:
            hits = _find_inline_option_spans(ln)
            if hits and (not has_upper_opts or hits[0][3].isupper()):
                starts.append(idx)
    return starts[-1] if starts else 0


def _highlight_line_options(md_text, selected_letters, is_neg, calls, token_prefix="OPTANS"):
    """Highlight line-based options like '(A) ...' or '(a). ...' in md_text.

    If uppercase options '(A)'/'(B)'... exist in md_text, only match uppercase
    option labels so lowercase statement items '(a)'/'(b)'/'(c)' are untouched.
    When a transcription repeats an earlier subquestion's options, only highlight
    the final option group.
    Returns (new_md_text, matched_letters).
    """
    lines = md_text.split("\n")
    has_upper_opts = _has_upper_options(lines)
    start_line = _find_last_option_group_start(lines, has_upper_opts)

    out = []
    matched = set()
    in_code = False
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.lstrip().startswith("```"):
            in_code = not in_code
            out.append(ln)
            i += 1
            continue
        if in_code or i < start_line or ln.lstrip().startswith("|"):
            out.append(ln)
            i += 1
            continue

        m = LINE_OPT_RE.match(ln)
        if m and (not has_upper_opts or m.group(2).isupper()):
            letter = m.group(2).upper()
            # Only treat as inline-option line if the sequential run starts at this line's leading option
            inline_hits = _find_inline_option_spans(ln)
            if len(inline_hits) >= 2 and inline_hits[0][0] == len(m.group(1)):
                if not has_upper_opts or inline_hits[0][3].isupper():
                    new_ln, m_in = _highlight_inline_line(ln, inline_hits, selected_letters, is_neg, calls, token_prefix)
                    matched |= m_in
                    out.append(new_ln)
                    i += 1
                    continue

            if letter in selected_letters:
                # Gather continuation lines belonging to this option
                block_lines = [ln]
                j = i + 1
                while j < len(lines):
                    nxt = lines[j]
                    if (
                        not nxt.strip()
                        or nxt.lstrip().startswith("```")
                        or nxt.lstrip().startswith("|")
                        or nxt.lstrip().startswith("<!--")
                        or LINE_OPT_RE.match(nxt)
                    ):
                        break
                    if re.match(r"^\s*(?:\(\d+\)|\d+\\?\.|[ivx]+\\?\.)", nxt, re.I):
                        break
                    block_lines.append(nxt)
                    j += 1

                last_body, trailing_br = _split_trailing_break(block_lines[-1])
                block_lines[-1] = last_body
                opt_md = "\n".join(block_lines)
                token = f"{token_prefix}{len(calls)}XX"
                calls[token] = _wrap_typst_ans(opt_md, is_neg)
                out.append(token + trailing_br)
                matched.add(letter)
                i = j
                continue

        # Also check if a non-option-starting line has inline options (e.g. "21\. $X_3$=? (a) 4, (b) 3, ...")
        if not m:
            inline_hits = _find_inline_option_spans(ln)
            if len(inline_hits) >= 2 and (not has_upper_opts or inline_hits[0][3].isupper()):
                new_ln, m_in = _highlight_inline_line(ln, inline_hits, selected_letters, is_neg, calls, token_prefix)
                matched |= m_in
                out.append(new_ln)
                i += 1
                continue

        out.append(ln)
        i += 1

    return "\n".join(out), matched


def _find_inline_option_spans(line):
    """Find sequential option markers (A)(B)... or (a)(b)... outside $...$ math."""
    if line.lstrip().startswith("|"):
        return []
    # Mask inline math $...$ and inline code `...` so we don't match inside them
    masked = list(line)
    in_math = False
    in_tick = False
    k = 0
    while k < len(masked):
        ch = masked[k]
        if ch == "\\" and k + 1 < len(masked):
            k += 2
            continue
        if ch == "`" and not in_math:
            in_tick = not in_tick
            masked[k] = " "
        elif ch == "$" and not in_tick:
            in_math = not in_math
            masked[k] = " "
        elif in_math or in_tick:
            masked[k] = " "
        k += 1
    clean = "".join(masked)

    hits = []
    for m in INLINE_OPT_RE.finditer(clean):
        letter = m.group(1)
        if letter.upper() in "ABCDEFGH":
            hits.append((m.start(), m.end(), letter.upper(), letter))

    # Filter to a valid sequential run starting at A (e.g., A, B, C...)
    if len(hits) < 2:
        return []
    best = []
    for start_idx, h in enumerate(hits):
        if h[2] != "A":
            continue
        run = [h]
        expected_ord = ord("B")
        for nxt in hits[start_idx + 1:]:
            if ord(nxt[2]) == expected_ord and (nxt[3].isupper() == h[3].isupper()):
                run.append(nxt)
                expected_ord += 1
        if len(run) > len(best):
            best = run
    return best if len(best) >= 2 else []


def _highlight_inline_line(line, hits, selected_letters, is_neg, calls, token_prefix):
    """Highlight selected inline option segments in a single line."""
    body, trailing_br = _split_trailing_break(line)
    pieces = []
    matched = set()
    pos = 0
    for idx, (start, _end, letter_up, _letter_raw) in enumerate(hits):
        if start > pos:
            pieces.append(body[pos:start])
        seg_end = hits[idx + 1][0] if idx + 1 < len(hits) else len(body)
        seg = body[start:seg_end]
        # Keep trailing separator (comma / fullwidth space / spaces) outside the colored span
        sep_m = re.search(r"([,，;；\u3000 \t]+)$", seg)
        if sep_m:
            seg_text = seg[:sep_m.start()]
            seg_sep = sep_m.group(1)
        else:
            seg_text = seg
            seg_sep = ""

        if letter_up in selected_letters:
            token = f"{token_prefix}{len(calls)}XX"
            calls[token] = _wrap_typst_ans(seg_text, is_neg)
            pieces.append(token + seg_sep)
            matched.add(letter_up)
        else:
            pieces.append(seg)
        pos = seg_end
    if pos < len(body):
        pieces.append(body[pos:])
    return "".join(pieces) + trailing_br, matched


def _highlight_tf_items(md_text, tf_map, calls, token_prefix="TFANS"):
    """Highlight multi-item T/F statements in md_text.

    tf_map: dict of normalized label (e.g. 'a', '1', '7-1') -> bool (True/False).
    Returns (new_md_text, matched_keys).
    """
    lines = md_text.split("\n")
    out = []
    matched = set()
    in_code = False

    def match_label(ln):
        # Match (a) ..., (1) ..., (a). ..., a\. ..., 1\. ..., 7-1 ...
        m = re.match(r"^[ \t]*\(([a-zA-Z0-9]+)\)\.?(?:[ \t]+|$)", ln)
        if m:
            k = m.group(1).lower()
            if k in tf_map:
                return k
        m = re.match(r"^[ \t]*(\d+-\d+)\.?(?:[ \t]+|$)", ln)
        if m:
            k = m.group(1).lower()
            if k in tf_map:
                return k
        m = re.match(r"^[ \t]*([a-zA-Z0-9]+)\\?\.[ \t]+", ln)
        if m:
            k = m.group(1).lower()
            if k in tf_map:
                return k
        return None

    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.lstrip().startswith("```"):
            in_code = not in_code
            out.append(ln)
            i += 1
            continue
        if in_code:
            out.append(ln)
            i += 1
            continue

        key = match_label(ln)
        if key is not None:
            is_true = tf_map[key]
            block_lines = [ln]
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                if (
                    not nxt.strip()
                    or nxt.lstrip().startswith("```")
                    or nxt.lstrip().startswith("|")
                    or nxt.lstrip().startswith("<!--")
                    or match_label(nxt) is not None
                ):
                    break
                block_lines.append(nxt)
                j += 1
            last_body, trailing_br = _split_trailing_break(block_lines[-1])
            block_lines[-1] = last_body
            item_md = "\n".join(block_lines)
            token = f"{token_prefix}{len(calls)}XX"
            calls[token] = _wrap_typst_ans(item_md, is_neg=not is_true)
            out.append(token + trailing_br)
            matched.add(key)
            i = j
            continue

        out.append(ln)
        i += 1

    return "\n".join(out), matched


def _parse_multi_tf(main_md):
    """Parse multi-item T/F answer.

    Returns (tf_map, extra_lines) if the entire answer is T/F items, else (None, None).
    tf_map maps lowercase key ('a', '1', '7-1') -> bool (True/False).
    extra_lines is a list of (is_neg, line_md) for items that carry an explanation or [?].
    """
    lines = [ln.strip() for ln in main_md.splitlines() if ln.strip()]
    # Case 1: Single line like "(1) T (2) F (3) T (4) T (5) T" or "(a) F (b) T (c) F (d) F"
    if len(lines) == 1:
        line = lines[0]
        tokens = list(INLINE_TF_TOKEN_RE.finditer(line))
        if len(tokens) >= 2:
            tf_map = {}
            for m in tokens:
                key = m.group(1).strip("()").lower()
                val = m.group(2).lower().startswith("t")
                tf_map[key] = val
            # Check if there is trailing commentary like [?] ...
            tail = line[tokens[-1].end():].strip()
            extra = [(False, tail)] if tail else []
            return tf_map, extra

    # Case 2: Multi-line where every line starts with (a)/(1)/7-1 + True/False/T/F
    if len(lines) >= 2:
        tf_map = {}
        extra = []
        for raw_ln in lines:
            ln, _ = _split_trailing_break(raw_ln)
            m = MULTI_TF_LINE_RE.match(ln)
            if not m:
                return None, None
            key = m.group(1).strip("()").lower()
            val = m.group(2).lower().startswith("t")
            rest = (m.group(3) or "").strip()
            tf_map[key] = val
            if rest:
                extra.append((not val, ln))
        return tf_map, extra

    return None, None


def _apply_grouped_mc(md_text, main_md, calls):
    """Handle grouped answers like 'Q21: (D)\\nQ22: (D)...'."""
    sub_answers = {}
    for ln in main_md.splitlines():
        m = GROUPED_Q_LINE_RE.match(ln.strip())
        if not m:
            return md_text, None, False
        qnum = m.group(1)
        ans_str = m.group(2).strip()
        letters = set(re.findall(r"\(([A-Z])\)", ans_str.split("[?]", 1)[0]))
        if not letters:
            return md_text, None, False
        sub_answers[qnum] = (letters, ans_str)

    if not sub_answers:
        return md_text, None, False

    # Split md_text into sections by sub-question number headers like "21\. ..." or "(21) ..."
    qnums_pat = "|".join(re.escape(n) for n in sub_answers)
    split_re = re.compile(rf"(?m)^(?=(?:{qnums_pat})\\\.|\((?:{qnums_pat})\)\.?[ \t])")
    parts = split_re.split(md_text)
    if len(parts) <= 1:
        return md_text, None, False

    out_parts = []
    unmatched = []
    for part in parts:
        hdr = re.match(rf"^(?:({qnums_pat})\\\.|\(({qnums_pat})\)\.?[ \t])", part)
        if not hdr:
            out_parts.append(part)
            continue
        qnum = hdr.group(1) or hdr.group(2)
        letters, ans_str = sub_answers[qnum]
        first_opt = re.search(r"(?m)^\s*\([A-Za-z]\)\.?\s*|\([a-zA-Z]\)\.?[ \t]", part)
        stem = part[:first_opt.start()] if first_opt else part
        is_neg = is_negative_stem(stem)
        new_part, matched = _highlight_line_options(part, letters, is_neg, calls, token_prefix="GRPANS")
        if matched < letters or "或" in ans_str or "均給分" in ans_str or "[?]" in ans_str:
            unmatched.append((is_neg, f"Q{qnum}: {ans_str}"))
        out_parts.append(new_part)

    return "".join(out_parts), unmatched, True


def _render_answer_block(lines_with_polarity):
    """Build a Typst answer block from [(is_neg, md_text), ...]."""
    rendered = []
    has_neg = any(neg for neg, _ in lines_with_polarity)
    has_pos = any(not neg for neg, _ in lines_with_polarity)
    bar_col = "COLOR_NEG" if (has_neg and not has_pos) else "COLOR_POS"
    for is_neg, text in lines_with_polarity:
        typ = md_to_typst(text).strip()
        fn = "ans-neg" if is_neg else "ans-pos"
        rendered.append(f"#{fn}[{typ}]")
    inner = " \\\n".join(rendered)
    return f"#ans-block({bar_col})[\n{inner}\n]"


def apply_answer_to_question(qid, md_text, calls, stats, include_explain=True):
    """Integrate _src/_a/<qid>.md (and optional _src/_e/<qid>.md) into md_text + trailing blocks.

    Returns (new_md_text, mark_str, extra_typst_block).
    """
    mark, main_md, note_lines, absent = load_answer_raw(qid)
    if absent:
        stats["missing"] += 1
        return md_text, "", "#ans-block(COLOR_NEG)[（缺解答）]"

    extra_blocks = []

    # 1. Pure or alternative/full-credit multiple choice
    if PURE_MC_RE.fullmatch(main_md) or ALT_MC_RE.fullmatch(main_md):
        letters = set(re.findall(r"\(([A-Z])\)", main_md.split("[?]", 1)[0]))
        md_lines = md_text.split("\n")
        has_upper = _has_upper_options(md_lines)
        opt_start = _find_last_option_group_start(md_lines, has_upper)
        # Use only the stem of the final subquestion (after any earlier option block)
        prev_opt_end = 0
        for idx in range(opt_start - 1, -1, -1):
            m_prev = LINE_OPT_RE.match(md_lines[idx])
            if m_prev and (not has_upper or m_prev.group(2).isupper()):
                prev_opt_end = idx + 1
                break
        stem = "\n".join(md_lines[prev_opt_end:opt_start]) if opt_start > 0 else md_text
        is_neg = is_negative_stem(stem)
        new_md, matched = _highlight_line_options(md_text, letters, is_neg, calls)
        if is_neg:
            stats["mc_neg"] += 1
        else:
            stats["mc_pos"] += 1

        needs_note = (
            matched < letters
            or "或" in main_md
            or "均給分" in main_md
            or "[?]" in main_md
        )
        if needs_note:
            if matched < letters:
                stats["mc_fallback"] += 1
            extra_blocks.append(_render_answer_block([(is_neg, f"**答：** {main_md}")]))
        md_text = new_md

    # 2. Grouped MC ("Q21: (D)\nQ22: (D)...")
    elif re.match(r"^Q\d+\s*:", main_md):
        new_md, unmatched, handled = _apply_grouped_mc(md_text, main_md, calls)
        if handled:
            stats["grouped_inline"] += 1
            md_text = new_md
            if unmatched:
                extra_blocks.append(_render_answer_block(unmatched))
        else:
            stats["written"] += 1
            extra_blocks.append(_render_answer_block([(False, f"**答：**\n\n{main_md}")]))

    # 3. Single-statement True/False
    elif SINGLE_TF_RE.fullmatch(main_md):
        is_true = main_md.lstrip().lower().startswith("t")
        stats["tf_single"] += 1
        extra_blocks.append(_render_answer_block([(not is_true, f"**答：** {main_md}")]))

    # 4. Multi-item True/False
    else:
        tf_map, tf_extra = _parse_multi_tf(main_md)
        if tf_map:
            new_md, matched = _highlight_tf_items(md_text, tf_map, calls)
            if len(matched) == len(tf_map):
                stats["tf_multi_inline"] += 1
                md_text = new_md
                if tf_extra:
                    extra_blocks.append(_render_answer_block(tf_extra))
            else:
                stats["tf_multi_block"] += 1
                # Color each T/F item line individually in the answer block
                per_line = []
                for ln in main_md.splitlines():
                    ln_clean, _ = _split_trailing_break(ln.strip())
                    if not ln_clean:
                        continue
                    m = MULTI_TF_LINE_RE.match(ln_clean)
                    if m:
                        per_line.append((not m.group(2).lower().startswith("t"), ln_clean))
                    else:
                        per_line.append((False, ln_clean))
                extra_blocks.append(_render_answer_block(per_line))
        else:
            # 5. Written / calculation / proof / Q&A / mixed subparts
            stats["written"] += 1
            raw_lines = [ln for ln in main_md.splitlines() if ln.strip()]
            # Check if this is a mixed multi-part answer with some False subparts
            has_tf_sub = any(MULTI_TF_LINE_RE.match(ln.strip()) for ln in raw_lines)
            if has_tf_sub and len(raw_lines) >= 2:
                per_line = []
                for idx, ln in enumerate(raw_lines):
                    ln_clean, _ = _split_trailing_break(ln.strip())
                    m = MULTI_TF_LINE_RE.match(ln_clean)
                    is_neg_line = bool(m and not m.group(2).lower().startswith("t"))
                    prefix = "**答：** " if idx == 0 else ""
                    per_line.append((is_neg_line, prefix + ln_clean))
                extra_blocks.append(_render_answer_block(per_line))
            else:
                extra_blocks.append(_render_answer_block([(False, f"**答：** {main_md}")]))

    if include_explain:
        expl_md = load_explanation_raw(qid)
        if expl_md:
            stats["explained"] = stats.get("explained", 0) + 1
            expl_typ = md_to_typst(expl_md).strip()
            sep = " \\\n" if re.match(r"^Q\d+\s*:", expl_md) else " "
            extra_blocks.append(f"#expl-block[#text(weight: \"bold\")[解析：]{sep}{expl_typ}]")

    if note_lines:
        note_md = "\n".join(note_lines)
        extra_blocks.append(f"#block(width: 100%, above: 0.35em, below: 0pt)[{md_to_typst(note_md).strip()}]")

    return md_text, mark, "\n".join(extra_blocks)


def build_combined_topic(
    src,
    out_pdf,
    color_pos=COLOR_POS,
    color_neg=COLOR_NEG,
    color_expl=COLOR_EXPL,
    gap=QUESTION_GAP,
    include_explain=True,
    stats=None,
):
    """Build one combined Question + Answer topic PDF."""
    if stats is None:
        stats = {
            "mc_pos": 0, "mc_neg": 0, "mc_fallback": 0,
            "grouped_inline": 0, "tf_single": 0,
            "tf_multi_inline": 0, "tf_multi_block": 0,
            "written": 0, "missing": 0, "explained": 0,
        }
    src = Path(src)
    man = json.loads((src / "manifest.json").read_text())
    qdir = src.parents[2] / "_q"
    skew_path = qdir / "deskew.json"
    skew = json.loads(skew_path.read_text()) if skew_path.exists() else {}
    qs = sorted(man["questions"], key=qkey)
    group = man["group"]
    title = f"{man['chapter']} - {man['topic']}"

    body = []
    exam_history = {}

    def render_question(i, q):
        md = qdir / f"{q['id']}.md"
        if not md.exists():
            raise SystemExit(f"missing transcription: {md}")
        md_text = md.read_text(encoding="utf-8")
        calls = {}

        # Deduplicate shared stems within the same exam (identical to build.py)
        paragraphs = re.split(r"\n\s*\n", md_text.strip())
        normalized = [normalize_paragraph(paragraph) for paragraph in paragraphs]
        exam_key = (q["year"], q["school"], q["paper"])
        previous = exam_history.setdefault(exam_key, [])
        max_match, ref_number = 0, None
        for earlier_paragraphs, earlier_number in previous:
            match = 0
            while (
                match < min(len(normalized), len(earlier_paragraphs))
                and normalized[match] == earlier_paragraphs[match]
            ):
                match += 1
            if match > max_match:
                max_match, ref_number = match, earlier_number
        exam_history[exam_key].append((normalized, i))
        if 1 <= max_match < len(paragraphs):
            token = f"STEMREF{len(calls)}XX"
            calls[token] = f"#text(size: 8pt, fill: luma(120))[題組題幹同第 {ref_number} 題]"
            paragraphs = [token, *paragraphs[max_match:]]
            md_text = "\n\n".join(paragraphs)

        if FIG_RE.search(md_text):
            img, _, _, _ = prepare_image(q, skew)
            md_text, figure_calls = crop_figures(q, md_text, img)
            calls.update(figure_calls)

        md_text, mark, answer_block = apply_answer_to_question(
            q["id"], md_text, calls, stats, include_explain=include_explain
        )

        content = md_to_typst(md_text)
        for token, call in calls.items():
            if token not in content:
                raise SystemExit(f"placeholder lost ({token}) for {q['id']}")
            content = content.replace(token, call)

        if answer_block:
            content = content + "\n" + answer_block

        src_line = f"{q['year']} 年　{q['school']}《{q['paper']}》　{q['qnum']}"
        qid_label = f"{mark} {q['id']}" if mark else q["id"]
        return f"""
#question({i}, {tstr(src_line)}, {tstr(qid_label)})[
{content}
]
"""

    numbered = numbering(man)
    if "sections" in man:
        printed = {}
        for index, section in enumerate(man["sections"]):
            refs = sorted({printed[qid] for qid in section["ids"] if qid in printed})
            heading = f'#text(size: 12pt, weight: "bold", {tstr(section["topic"])})'
            if refs:
                ref_text = "另見：第 " + "、".join(map(str, refs)) + " 題"
                heading += f'\n#v(0.15em)\n#text(size: 8pt, fill: luma(120), {tstr(ref_text)})'
            body.append(f"""
#block(sticky: true, width: 100%)[
{heading}
#v(0.35em)
]
""")
            for n, q, owner in numbered:
                if owner != index:
                    continue
                body.append(render_question(n, q))
                printed[q["id"]] = n
    else:
        for i, q, _ in numbered:
            body.append(render_question(i, q))

    schools = "・".join(sorted({q["school"] for q in qs}, key=lambda s: SCHOOL_ORDER.get(s, 9)))
    subtitle = f"收錄 {len(man['sections'])} 個主題" if "sections" in man else man["unit_key"]
    doc = f"""
#let FONT = {FONTS[group]}
#let GAP = {gap}
#let COLOR_POS = rgb({tstr(color_pos)})
#let COLOR_NEG = rgb({tstr(color_neg)})
#let COLOR_EXPL = rgb({tstr(color_expl)})
#let ans-pos(body) = {{ set text(fill: COLOR_POS); body }}
#let ans-neg(body) = {{ set text(fill: COLOR_NEG); body }}
#let ans-block(col, body) = block(
  width: 100%,
  above: 0.5em,
  below: 0pt,
  inset: (left: 7pt, y: 2pt),
  stroke: (left: 1.8pt + col),
  body,
)
#let expl-block(body) = block(
  width: 100%,
  above: 0.45em,
  below: 0pt,
  inset: (left: 7pt, y: 2pt),
  stroke: (left: 1.5pt + luma(185)),
  {{ set text(size: 9pt, fill: COLOR_EXPL); body }},
)
#let ident = sym.equiv

#set document(title: {tstr(title + "（題目與解答）")})
#set page(paper: "a4", margin: (x: 1.5cm, top: 1.8cm, bottom: 1.8cm),
  footer: context [#set text(size: 8pt, fill: luma(110))
    #{tstr(title)} #h(1fr) #counter(page).display("1 / 1", both: true)])
#set text(font: FONT, size: 10pt, lang: "zh", region: "tw")
#show math.equation: set text(font: ("New Computer Modern Math", "Noto Serif TC"))
#set par(justify: true, leading: 0.75em, spacing: 0.9em)
#show math.mat: it => math.display(it)
#show math.cases: it => math.display(it)
#show raw: set text(font: ("DejaVu Sans Mono", "Noto Serif TC"), size: 8.5pt)
#show raw.where(block: true): it => block(width: 100%, inset: (left: 1.2em, y: 4pt), it)
#show "[?]": it => text(fill: rgb("#c0392b"), weight: "bold", it)
#let blockquote(body) = block(inset: (left: 8pt), stroke: (left: 1.5pt + luma(170)), text(size: 8.5pt, fill: luma(70), body))
#let horizontalrule = line(length: 100%, stroke: 0.5pt + luma(170))

#let fig-crop(path, w, h, frac) = {{
  let maxh = 18cm
  let width = calc.min(18 * frac, maxh / 1cm * w / h) * 1cm
  block(width: 100%, align(center, image(path, width: width)))
}}

#let question(n, src, qid, body) = {{
  let head = block(sticky: true, width: 100%, {{
    line(length: 100%, stroke: 0.8pt)
    v(-0.3em)
    grid(columns: (auto, 1fr, auto), column-gutter: 0.8em,
      text(weight: "bold", size: 11pt)[第 #n 題],
      align(horizon, text(weight: "bold")[#src]),
      align(horizon, text(size: 7pt, fill: luma(140), qid)))
    v(0.3em)
  }})
  context {{
    let h = measure(block(width: 18cm, {{ head; body }})).height
    block(width: 100%, breakable: h > 12cm, {{ head; body }})
  }}
  v(GAP)
}}

#align(center)[
  #text(size: 16pt, weight: "bold", {tstr(title)}) \\
  #v(0.2em)
  #text(size: 9pt, fill: luma(80))[{group}｜{man['subject']}｜{schools}｜民國 100–107 年｜共 {len(qs)} 題] \\
  #text(size: 8pt, fill: luma(120), {tstr(subtitle)})
]
#v(0.8em)
{''.join(body)}
"""
    typ = CACHE / "typ_combined" / (re.sub(r"[^\w.-]+", "_", f"{group}_{title}") + ".typ")
    typ.parent.mkdir(parents=True, exist_ok=True)
    typ.write_text(doc, encoding="utf-8")
    Path(out_pdf).parent.mkdir(parents=True, exist_ok=True)
    typst.compile(str(typ), output=str(out_pdf), root="/", font_paths=FONT_DIRS)
    return len(qs)


def _prefetch_figures(manifests):
    """Download and deskew all figure images in parallel before compiling."""
    qdir = PE / "_src" / "_q"
    skew_path = qdir / "deskew.json"
    skew = json.loads(skew_path.read_text()) if skew_path.exists() else {}
    needed = {}
    for m in manifests:
        for q in m["questions"]:
            qid = q["id"]
            if qid in needed:
                continue
            md_path = qdir / f"{qid}.md"
            if md_path.exists() and FIG_RE.search(md_path.read_text(encoding="utf-8")):
                needed[qid] = q
    if not needed:
        return
    print(f"Prefetching {len(needed)} figure images...", flush=True)

    def _job(q):
        prepare_image(q, skew)

    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(_job, needed.values()))


def build_all_tiers(
    out_dir,
    color_pos=COLOR_POS,
    color_neg=COLOR_NEG,
    color_expl=COLOR_EXPL,
    gap=QUESTION_GAP,
    include_explain=True,
):
    """Build all 8 Tier combined Question + Answer PDFs (same grouping as tiers.py)."""
    out_dir = Path(out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    fontdir = os.environ.get("TIKU_FONTS", FONT_DIRS[0])
    N = lambda s: s.replace("／", "/").strip()
    esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')

    mans = {}
    all_manifests = []
    for mf in glob.glob(str(PE / "_src/*/*/*/manifest.json")):
        p = Path(mf)
        g = p.parts[-4]
        if g not in ("計系", "資演", "數學"):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        d["_src_dir"] = p.parent
        mans.setdefault((g, N(d["chapter"])), []).append(d)
        all_manifests.append(d)

    _prefetch_figures(all_manifests)
    promotions = json.loads((PE / "_src/_index/tier-promote.json").read_text(encoding="utf-8"))

    stats = {
        "mc_pos": 0, "mc_neg": 0, "mc_fallback": 0,
        "grouped_inline": 0, "tf_single": 0,
        "tf_multi_inline": 0, "tf_multi_block": 0,
        "written": 0, "missing": 0, "explained": 0,
    }

    with tempfile.TemporaryDirectory(prefix="combined-tiers-") as tmp_str:
        TMP = Path(tmp_str)
        # Compile every topic once into TMP/topics/
        topic_pdfs = {}
        for m in all_manifests:
            g = m["group"]
            key = (g, m["chapter"], m["topic"])
            tpdf = TMP / "topics" / g / f"{m['chapter']} - {m['topic']}.pdf"
            build_combined_topic(
                m["_src_dir"],
                tpdf,
                color_pos=color_pos,
                color_neg=color_neg,
                color_expl=color_expl,
                gap=gap,
                include_explain=include_explain,
                stats=stats,
            )
            topic_pdfs[key] = tpdf

        for g in ("計系", "資演", "數學"):
            allm = [m for (gg, _), ms in mans.items() if gg == g for m in ms]
            cand = sorted(
                (m for m in allm if m["topic"] != "其他主題"),
                key=lambda m: (-len(m["questions"]), m["chapter"], unit_order(m["unit_key"])),
            )
            tot = sum(len(m["questions"]) for m in cand)
            cum = 0
            tier_of = {}
            for m in cand:
                tier_of[id(m)] = "1" if cum < 0.5 * tot else "2" if cum < 0.85 * tot else "3"
                cum += len(m["questions"])
            for m in allm:
                tier_of.setdefault(id(m), "3")
            for ch, tp in promotions[g]:
                hit = [
                    m for m in allm
                    if m["chapter"] == ch and (
                        m["topic"] == tp
                        if tp in ("全章", "其他主題", "Binary Tree", "B Tree", "Rank", "Subspace", "Johnson")
                        else m["topic"].startswith(tp)
                    )
                ]
                assert len(hit) == 1, (g, ch, tp, [m["topic"] for m in hit])
                tier_of[id(hit[0])] = "1"
            if g == "數學":
                for k in tier_of:
                    tier_of[k] = {"1": "1", "2": "1", "3": "2"}[tier_of[k]]

            for t in ("1", "2", "3"):
                title = f"{g} - Tier {t} 題目與解答"
                if not any(tier_of[id(m)] == t for m in allm):
                    (out_dir / f"{title}.pdf").unlink(missing_ok=True)
                    continue

                PARTS = {"計系": ["計算機組織", "作業系統"], "數學": ["離散數學", "線性代數"]}.get(g, [None])
                part_of = lambda m: m["subject"].split("、")[0] if PARTS[0] else None
                parts = []
                for P in PARTS:
                    byc = {}
                    for m in allm:
                        if tier_of[id(m)] == t and part_of(m) == P:
                            byc.setdefault(m["chapter"], []).append(m)
                    items = []
                    for ch, ms in byc.items():
                        ms.sort(key=lambda m: (m["topic"] == "其他主題", -len(m["questions"]), unit_order(m["unit_key"])))
                        items.append((ch, ms))
                    items.sort(key=lambda it: -sum(len(m["questions"]) for m in it[1] if m["topic"] != "其他主題"))
                    if items:
                        parts.append((P, items))

                chs = [it for _, items in parts for it in items]
                rows = []
                for P, items in parts:
                    if P:
                        rows.append("  table.hline(stroke: 0.7pt),")
                        rows.append(f'  table.cell(colspan: 2, align: center, inset: (y: SIZEY))[#text(weight: "bold", "{P}")],')
                        rows.append("  table.hline(stroke: 0.7pt),")
                    for i, (ch, ms) in enumerate(items):
                        if i:
                            rows.append("  table.hline(stroke: 0.4pt + luma(120)),")
                        for m in ms:
                            name = m["topic"] if m["topic"] not in ("其他主題", "全章") else f"{ch} - {m['topic']}"
                            rows.append(f'  "{esc(name)}", [{len(m["questions"])} 題],')
                R = sum(len(ms) for _, ms in chs) + 1 + 1.3 * sum(1 for P, _ in parts if P)
                size = max(7.5, min(11.0, 620 / (R * 1.85)))
                rows = [r.replace("SIZEY", f"{size * 0.45:.1f}pt") for r in rows]

                cover = f'''#set page(paper: "a4", margin: (x: 2cm, y: 1.5cm))
#set text(font: {FONTS[g]}, lang: "zh", region: "tw")
#set document(title: "{esc(title)}")
#let COLOR_POS = rgb("{esc(color_pos)}")
#let COLOR_NEG = rgb("{esc(color_neg)}")
#align(center + horizon)[
  #text(size: 28pt, weight: "bold", "{esc(title)}")
  #v(0.4em)
  #text(size: 13pt, fill: luma(60), "台清交 100 － 107 年資工所考古題｜題目＋解答合訂本")
  #v(0.5em)
  #text(size: 9.5pt)[
    #text(fill: COLOR_POS, weight: "bold")[■ 綠色] 正向選項／是非 True／非選答案 #h(1.2em)
    #text(fill: COLOR_NEG, weight: "bold")[■ 紅色] 選錯題選項（wrong / false / incorrect）／是非 False
  ]
  #v(1.1em)
  #set text(size: {size:.1f}pt)
  #table(columns: 2, stroke: none, align: (left, right), column-gutter: 2.5em,
    inset: (x: 0.3em, y: {size * 0.4:.1f}pt),
  table.hline(stroke: 1.2pt),
  table.header([*知識點*], [*題數*]),
{chr(10).join(rows) if parts[0][0] else "  table.hline(stroke: 0.7pt)," + chr(10) + chr(10).join(rows)}
  table.hline(stroke: 1.2pt),
  )
]
'''
                cp = TMP / f"cover-{g}-{t}.typ"
                cp.write_text(cover, encoding="utf-8")
                cpdf = TMP / f"cover-{g}-{t}.pdf"
                cpdf.write_bytes(typst.compile(str(cp), font_paths=[fontdir]))

                w = PdfWriter()
                w.append(str(cpdf), outline_item=None)
                w.add_outline_item(title="封面", page_number=0)
                sp = TMP / f"scoring-{g}.typ"
                sp.write_text(scoring_page(g, FONTS[g]), encoding="utf-8")
                spdf = TMP / f"scoring-{g}.pdf"
                spdf.write_bytes(typst.compile(str(sp), font_paths=[fontdir]))
                w.append(str(spdf), outline_item=None)
                w.add_outline_item(title="計分方式", page_number=1)

                pos = {}
                for P, items in parts:
                    for ch, ms in items:
                        for m in ms:
                            pos[id(m)] = len(w.pages)
                            pdf = topic_pdfs[(g, m["chapter"], m["topic"])]
                            w.append(str(pdf), outline_item=None)
                for P, items in parts:
                    top = w.add_outline_item(title=P, page_number=pos[id(items[0][1][0])]) if P else None
                    for ch, ms in items:
                        parent = w.add_outline_item(title=ch, page_number=pos[id(ms[0])], parent=top)
                        for m in ms:
                            w.add_outline_item(title=m["topic"], page_number=pos[id(m)], parent=parent)
                out_pdf = out_dir / f"{title}.pdf"
                w.write(str(out_pdf))
                print(
                    f"{out_pdf.name}: {len(chs)} chapters, "
                    f"{sum(len(x[1]) for x in chs)} topics, "
                    f"{len(w.pages)} pages, {out_pdf.stat().st_size / 1e6:.1f} MB",
                    flush=True,
                )

    print("Stats (occurrences across topics):", json.dumps(stats, ensure_ascii=False))
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path.home() / "tiers" / "combined")
    parser.add_argument("--topic", nargs=2, metavar=("SRC_DIR", "OUT_PDF"), help="Build a single topic PDF")
    parser.add_argument("--color-pos", default=COLOR_POS, help=f"Positive answer color (default {COLOR_POS})")
    parser.add_argument("--color-neg", default=COLOR_NEG, help=f"Negative answer color (default {COLOR_NEG})")
    parser.add_argument("--color-expl", default=COLOR_EXPL, help=f"Explanation text color (default {COLOR_EXPL})")
    parser.add_argument("--gap", default=QUESTION_GAP, help=f"Gap between questions (default {QUESTION_GAP})")
    parser.add_argument("--no-explain", action="store_true", help="Omit _src/_e/ explanations")
    args = parser.parse_args(argv)

    if args.topic:
        n = build_combined_topic(
            args.topic[0],
            args.topic[1],
            color_pos=args.color_pos,
            color_neg=args.color_neg,
            color_expl=args.color_expl,
            gap=args.gap,
            include_explain=not args.no_explain,
        )
        print(f"built {args.topic[1]} with {n} questions")
    else:
        build_all_tiers(
            args.out,
            color_pos=args.color_pos,
            color_neg=args.color_neg,
            color_expl=args.color_expl,
            gap=args.gap,
            include_explain=not args.no_explain,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
