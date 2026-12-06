"""Slides 1-5: title, problem, flow, under-the-hood, token anatomy."""
from deck_lib import (Inches, Pt, NAVY, NAVY2, TEAL, CYAN, INK, MUTED, WHITE, AMBER,
                      GREEN, REDDT, LIGHT, CODEBG, CODE, BODY, add_slide, box, R, add_text,
                      add_arrow, header, footer, chip, code_panel,
                      PP_ALIGN, MSO_ANCHOR, MSO_SHAPE)

# ---------------------------------------------------------------- slide 1
def slide1(prs):
    s = add_slide(prs, dark=True)
    add_text(s, Inches(0.9), Inches(1.15), Inches(11.5), Inches(0.4),
             [{"runs": [R("PII ENCRYPTION FOR LLM TRAFFIC", 13, True, c=CYAN)]}])
    add_text(s, Inches(0.9), Inches(1.62), Inches(11.5), Inches(1.3),
             [{"runs": [R("Identity Guard", 54, True, c=WHITE)]}])
    add_text(s, Inches(0.9), Inches(2.95), Inches(11.2), Inches(1.5), [
        {"runs": [R("Make sure no PII entities ever reach your LLM service provider. ", 17, c=RGBW()),
                  R("They are encrypted in place before they leave — and the LLM's response is decrypted back when it comes home.", 17, c=RGBW())], "line": 1.25},
    ])
    x = Inches(0.9)
    for t in ["FastAPI", "Microsoft Presidio", "AES-256-GCM", "Docker Compose"]:
        c = chip(s, x, Inches(4.55), t, fill=NAVY2)
        x = c.left + c.width + Inches(0.22)
    add_text(s, Inches(0.9), Inches(5.35), Inches(11), Inches(0.4),
             [{"runs": [R("http://<host>:8844", 14, True, c=CYAN, f=CODE)]}])
    box(s, Inches(0.9), Inches(6.6), Inches(2.2), Pt(3), fill=TEAL, shape=MSO_SHAPE.RECTANGLE)

def RGBW():
    return WHITE

# ---------------------------------------------------------------- slide 2
def slide2(prs):
    s = add_slide(prs)
    header(s, "Why this exists", "LLM APIs are a PII leak path", 2)
    cards = [
        ("1", "Prompts carry sensitive values",
         "Names, SSNs, phone numbers, emails, IBANs and wallet addresses live in the very text you send to the model."),
        ("2", "Providers see what you send",
         "The text goes to external infrastructure — it may be logged, retained, or used to improve their models."),
        ("3", "Compliance demands minimization",
         "GDPR, HIPAA and PCI-DSS expect PII shared with processors to be minimized and protected."),
    ]
    y = Inches(1.75)
    for num, title, body in cards:
        box(s, Inches(0.6), y, Inches(7.2), Inches(1.35), fill=WHITE, line=MUTED, radius=0.09)
        box(s, Inches(0.85), y + Inches(0.32), Inches(0.62), Inches(0.62), fill=LIGHT, shape=MSO_SHAPE.OVAL)
        add_text(s, Inches(0.85), y + Inches(0.32), Inches(0.62), Inches(0.62),
                 [{"runs": [R(num, 20, True, c=TEAL)], "align": PP_ALIGN.CENTER}],
                 anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, Inches(1.75), y + Inches(0.18), Inches(5.9), Inches(1.05), [
            {"runs": [R(title, 13.5, True, c=NAVY)]},
            {"runs": [R(body, 11, c=MUTED)], "sb": 2, "line": 1.12},
        ])
        y += Inches(1.62)
    # right callout
    box(s, Inches(8.1), Inches(1.75), Inches(4.63), Inches(3.0), fill=NAVY, radius=0.08)
    add_text(s, Inches(8.4), Inches(2.05), Inches(4.05), Inches(2.5), [
        {"runs": [R("But stripping PII breaks the conversation.", 15, True, c=WHITE)]},
        {"runs": [R("The LLM still has to talk about that person and that number. Deletion loses context; naive hashing breaks cross-references.", 11.5, c=RGBW())], "sb": 8, "line": 1.25},
    ])
    # bottom fix bar
    box(s, Inches(0.6), Inches(5.25), Inches(12.13), Inches(1.1), fill=TEAL, radius=0.12)
    add_text(s, Inches(0.95), Inches(5.25), Inches(11.5), Inches(1.1), [
        {"runs": [R("The fix:  ", 15, True, c=WHITE),
                  R("hide the values, keep the structure — encrypt each PII span in place, and decrypt it back on the way home.", 15, c=WHITE)], "line": 1.2},
    ], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- slide 3
def _node(s, x, y, w, h, title, caption, fill, tcolor, cc=None):
    box(s, x, y, w, h, fill=fill, radius=0.12)
    add_text(s, x + Inches(0.12), y + Inches(0.1), w - Inches(0.24), h - Inches(0.2), [
        {"runs": [R(title, 13.5, True, c=tcolor)], "align": PP_ALIGN.CENTER},
        {"runs": [R(caption, 9.5, c=cc or MUTED)], "align": PP_ALIGN.CENTER, "sb": 2},
    ], anchor=MSO_ANCHOR.MIDDLE)

def slide3(prs):
    s = add_slide(prs)
    header(s, "How it works", "Encrypt out · decrypt in — two API calls", 3)
    add_text(s, Inches(0.6), Inches(1.55), Inches(12), Inches(0.3),
             [{"runs": [R("OUTBOUND  →", 11, True, c=TEAL)]}])
    # row 1 (left to right)
    _node(s, Inches(0.6), Inches(1.9), Inches(2.15), Inches(1.15), "Your app", "original text with PII", WHITE, NAVY)
    _node(s, Inches(3.75), Inches(1.9), Inches(2.85), Inches(1.15), "POST /v1/encrypt", "PII values → sealed …-pii tokens", TEAL, WHITE, WHITE)
    _node(s, Inches(7.6), Inches(1.9), Inches(2.5), Inches(1.15), "Sanitized text", "name is …-pii · phone is …-pii", LIGHT, NAVY)
    _node(s, Inches(11.1), Inches(1.9), Inches(1.63), Inches(1.15), "LLM provider", "no raw PII inside", NAVY, WHITE, WHITE)
    for x1, x2 in [(2.78, 3.70), (6.65, 7.55), (10.15, 11.05)]:
        add_arrow(s, Inches(x1), Inches(2.48), Inches(x2), Inches(2.48), color=TEAL)
    # row 2 (right to left)
    add_text(s, Inches(0.6), Inches(3.55), Inches(12), Inches(0.3),
             [{"runs": [R("RETURN  ←", 11, True, c=CYAN)]}])
    _node(s, Inches(11.1), Inches(3.9), Inches(1.63), Inches(1.15), "LLM provider", "reply keeps the …-pii tokens", NAVY, WHITE, WHITE)
    _node(s, Inches(7.6), Inches(3.9), Inches(2.5), Inches(1.15), "Response text", "tokens travel through", LIGHT, NAVY)
    _node(s, Inches(3.75), Inches(3.9), Inches(2.85), Inches(1.15), "POST /v1/decrypt", "tokens → original PII values", TEAL, WHITE, WHITE)
    _node(s, Inches(0.6), Inches(3.9), Inches(2.15), Inches(1.15), "Your app", "final answer, PII restored", WHITE, NAVY)
    for x1, x2 in [(11.05, 10.15), (7.55, 6.65), (3.70, 2.78)]:
        add_arrow(s, Inches(x1), Inches(4.48), Inches(x2), Inches(4.48), color=TEAL)
    # golden rule
    box(s, Inches(0.6), Inches(5.55), Inches(12.13), Inches(1.0), fill=WHITE, line=TEAL, radius=0.14)
    add_text(s, Inches(0.95), Inches(5.55), Inches(11.5), Inches(1.0), [
        {"runs": [R("Golden rule:  ", 14, True, c=TEAL),
                  R("only the output of POST /v1/encrypt ever reaches the LLM provider — never the original text.", 14, c=INK)], "line": 1.15},
    ], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- slide 4
def slide4(prs):
    s = add_slide(prs)
    header(s, "Under the hood", "Detect → Encrypt → Swap", 4)
    cards = [
        ("1", "Detect", "Microsoft Presidio 2.2.366 (spaCy NLP + regex recognizers) finds 10 entity types — PERSON, US_SSN, LOCATION, PHONE_NUMBER, EMAIL_ADDRESS, CREDIT_CARD, CRYPTO, IBAN, IP, MAC. A per-request min_score tunes confidence."),
        ("2", "Encrypt", "Each detected value is sealed with AES-256-GCM under a key derived from CRYPTO_KEY in .env. A fresh 12-byte nonce per value — the same name seals to a different token every time."),
        ("3", "Swap", "Only the PII span is replaced by a <payload>-pii token. Punctuation, spacing and everything else stay identical — the LLM keeps full context of your question."),
    ]
    x = Inches(0.6)
    for num, title, body in cards:
        box(s, x, Inches(1.75), Inches(3.93), Inches(3.5), fill=WHITE, line=MUTED, radius=0.07)
        box(s, x + Inches(0.3), Inches(2.05), Inches(0.66), Inches(0.66), fill=TEAL, shape=MSO_SHAPE.OVAL)
        add_text(s, x + Inches(0.3), Inches(2.05), Inches(0.66), Inches(0.66),
                 [{"runs": [R(num, 20, True, c=WHITE)], "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, x + Inches(0.3), Inches(2.95), Inches(3.35), Inches(2.1), [
            {"runs": [R(title, 17, True, c=NAVY)]},
            {"runs": [R(body, 11, c=MUTED)], "sb": 6, "line": 1.22},
        ])
        x += Inches(4.1)
    box(s, Inches(0.6), Inches(5.55), Inches(12.13), Inches(1.0), fill=NAVY, radius=0.12)
    add_text(s, Inches(0.95), Inches(5.55), Inches(11.5), Inches(1.0), [
        {"runs": [R("Stateless by design — no database.  ", 13.5, True, c=CYAN),
                  R("Any replica holding the same CRYPTO_KEY can decrypt any token, anywhere, at any time.", 13.5, c=WHITE)], "line": 1.15},
    ], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- slide 5
def slide5(prs):
    s = add_slide(prs)
    header(s, "The token", "A self-contained sealed value", 5)
    box(s, Inches(0.6), Inches(1.7), Inches(12.13), Inches(1.5), fill=CODEBG, radius=0.08)
    add_text(s, Inches(1.0), Inches(1.7), Inches(11.4), Inches(1.5), [
        {"runs": [R("zG1hV2x8qA…Kv7R", 30, True, c=WHITE, f=CODE),
                  R("-pii", 30, True, c=TEAL, f=CODE)]},
    ], anchor=MSO_ANCHOR.MIDDLE)
    rows = [
        (TEAL, "payload (39+ chars)", "base64url( 12-byte nonce  ‖  AES-256-GCM ciphertext  ‖  16-byte auth tag )"),
        (CYAN, "-pii", "literal, case-sensitive suffix marking the string as a PII token"),
    ]
    y = Inches(3.45)
    for c, k, v in rows:
        box(s, Inches(0.6), y + Inches(0.06), Inches(0.28), Inches(0.28), fill=c, shape=MSO_SHAPE.OVAL)
        add_text(s, Inches(1.05), y, Inches(3.4), Inches(0.4),
                 [{"runs": [R(k, 12.5, True, c=NAVY, f=CODE)]}], anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, Inches(4.6), y, Inches(8.1), Inches(0.4),
                 [{"runs": [R(v, 11.5, c=MUTED)]}], anchor=MSO_ANCHOR.MIDDLE)
        y += Inches(0.55)
    props = [
        ("Self-contained", "Store, forward or log it — the service keeps no state about it."),
        ("Non-deterministic", "Fresh nonce every call: same value → different token each time."),
        ("Tamper-evident", "GCM auth fails → token is preserved and counted in failed_count. No data loss."),
        ("Type-agnostic", "Entity type is NOT in the token — it is reported in the detected map."),
        ("Backward compatible", "Legacy [[PII:TYPE:payload]] tokens from earlier versions still decrypt."),
    ]
    xs = [Inches(0.6), Inches(4.68), Inches(8.76)]
    ys = [Inches(4.65), Inches(5.85)]
    for i, (t, b) in enumerate(props):
        x, y = xs[i % 3], ys[i // 3]
        box(s, x, y, Inches(3.93), Inches(1.05), fill=WHITE, line=MUTED, radius=0.1)
        add_text(s, x + Inches(0.22), y + Inches(0.12), Inches(3.5), Inches(0.85), [
            {"runs": [R("• ", 12, True, c=TEAL), R(t, 12, True, c=NAVY)]},
            {"runs": [R(b, 9.5, c=MUTED)], "sb": 2, "line": 1.1},
        ])

def build(prs):
    for f in (slide1, slide2, slide3, slide4, slide5):
        f(prs)
