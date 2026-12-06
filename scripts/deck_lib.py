"""Shared helpers + palette for the Identity Guard PowerPoint deck."""
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml.ns import qn
from pptx import Presentation

# ---- palette -------------------------------------------------------------
NAVY   = RGBColor(0x0F, 0x2A, 0x4A)
NAVY2  = RGBColor(0x16, 0x38, 0x5F)
TEAL   = RGBColor(0x14, 0xB8, 0xA6)
CYAN   = RGBColor(0x22, 0xD3, 0xEE)
INK    = RGBColor(0x1E, 0x29, 0x3B)
MUTED  = RGBColor(0x64, 0x74, 0x8B)
BG     = RGBColor(0xF6, 0xF8, 0xFA)
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
AMBER  = RGBColor(0xF5, 0x9E, 0x0B)
RED    = RGBColor(0xDC, 0x26, 0x26)
GREEN  = RGBColor(0x05, 0x96, 0x69)
CODEBG = RGBColor(0x0B, 0x1F, 0x3A)
CODEIN = RGBColor(0xD7, 0xE4, 0xF7)
LIGHT  = RGBColor(0xE8, 0xF6, 0xF4)   # light teal tint
REDDT  = RGBColor(0xFE, 0xF2, 0xF2)

BODY = "Calibri"
CODE = "Consolas"
SW, SH = Inches(13.333), Inches(7.5)
TOTAL = 10

def new_pres():
    prs = Presentation()
    prs.slide_width, prs.slide_height = SW, SH
    return prs

def add_slide(prs, dark=False):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    box(s, 0, 0, SW, SH, fill=NAVY if dark else BG, shape=MSO_SHAPE.RECTANGLE)
    return s

def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=None):
    sp = slide.shapes.add_shape(shape, x, y, w, h)
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid(); sp.fill.fore_color.rgb = fill
    if line is None:
        sp.line.fill.background()
    else:
        sp.line.color.rgb = line; sp.line.width = Pt(1.25)
    sp.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            sp.adjustments[0] = radius
        except Exception:
            pass
    return sp

def R(t, s=12, b=False, i=False, c=None, f=None):
    return {"t": t, "s": s, "b": b, "i": i, "c": c if c is not None else INK, "f": f}

def add_text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP):
    """paras: list of dicts {runs:[R(...), ...], align, sb, sa, line}"""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    first = True
    for p in paras:
        para = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        para.alignment = p.get("align", PP_ALIGN.LEFT)
        if p.get("sb") is not None: para.space_before = Pt(p["sb"])
        if p.get("sa") is not None: para.space_after = Pt(p["sa"])
        if p.get("line") is not None: para.line_spacing = p["line"]
        for r in p["runs"]:
            run = para.add_run(); run.text = r["t"]
            f = run.font
            f.size = Pt(r["s"]); f.bold = r["b"]; f.italic = r["i"]
            f.name = r["f"] or BODY; f.color.rgb = r["c"]
    return tb

def add_arrow(slide, x1, y1, x2, y2, color=TEAL, width=2.5):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x1, y1, x2, y2)
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    ln = conn.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    conn.shadow.inherit = False
    return conn

def header(slide, kicker, title, page, dark=False):
    kc = CYAN if dark else TEAL
    tc = WHITE if dark else NAVY
    add_text(slide, Inches(0.6), Inches(0.36), Inches(12), Inches(0.3),
             [{"runs": [R(kicker.upper(), 11, True, c=kc)]}])
    add_text(slide, Inches(0.6), Inches(0.60), Inches(12.1), Inches(0.6),
             [{"runs": [R(title, 27, True, c=tc)]}])
    box(slide, Inches(0.6), Inches(1.30), Inches(12.13), Pt(2.4),
        fill=CYAN if dark else TEAL, shape=MSO_SHAPE.RECTANGLE)
    footer(slide, page, dark)

def footer(slide, page, dark=False):
    c = RGBColor(0x8F, 0xA6, 0xC4) if dark else MUTED
    add_text(slide, Inches(0.6), Inches(7.13), Inches(8), Inches(0.25),
             [{"runs": [R("Identity Guard — PII encryption for LLM traffic", 9, c=c)]}])
    add_text(slide, Inches(11.33), Inches(7.13), Inches(1.4), Inches(0.25),
             [{"runs": [R(f"{page} / {TOTAL}", 9, c=c)], "align": PP_ALIGN.RIGHT}])

def chip(slide, x, y, text, fill=NAVY2, textc=WHITE, s=11):
    w = Inches(0.3 + 0.095 * len(text))
    c = box(slide, x, y, w, Inches(0.36), fill=fill, radius=0.5)
    tf = c.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = text
    r.font.size = Pt(s); r.font.bold = True; r.font.name = BODY; r.font.color.rgb = textc
    return c

def code_panel(slide, x, y, w, h, label, lines, label_c=CYAN, line_s=9):
    """Dark code panel: small label + monospace lines (list of (text, color, bold))."""
    box(slide, x, y, w, h, fill=CODEBG, radius=0.06)
    paras = [{"runs": [R(label, 9.5, True, c=label_c)], "sa": 4}]
    for t, c, b in lines:
        paras.append({"runs": [R(t, line_s, b, c=CODEIN if c is None else c, f=CODE)], "line": 1.12})
    add_text(slide, x + Inches(0.18), y + Inches(0.14), w - Inches(0.36), h - Inches(0.28), paras)
