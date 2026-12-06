"""Slides 6-10: API reference, live demo, security, ops, close."""
from deck_lib import (Inches, Pt, NAVY, NAVY2, TEAL, CYAN, INK, MUTED, WHITE, AMBER,
                      GREEN, CODEIN, LIGHT, CODE, BODY, add_slide, box, R, add_text,
                      add_arrow, header, footer, chip, code_panel,
                      PP_ALIGN, MSO_ANCHOR, MSO_SHAPE)

# ---------------------------------------------------------------- slide 6
def slide6(prs):
    s = add_slide(prs)
    header(s, "Reference", "Four endpoints. Two of them matter.", 6)
    # table: method, path, auth, description
    rows, cols = 5, 4
    x, y, w, h = Inches(0.6), Inches(1.8), Inches(8.0), Inches(3.3)
    tbl = s.shapes.add_table(rows, cols, x, y, w, h).table
    widths = [1.15, 2.1, 1.35, 3.4]
    for i, cw in enumerate(widths):
        tbl.columns[i].width = Inches(cw)
    data = [
        ("METHOD", "PATH", "AUTH", "WHAT IT DOES"),
        ("GET", "/health", "—", "Liveness probe — status, version, Presidio version"),
        ("GET", "/", "—", "Service info + endpoint index"),
        ("POST", "/v1/encrypt", "X-API-Key", "Detects PII, replaces each span with a …-pii token"),
        ("POST", "/v1/decrypt", "X-API-Key", "Restores original values (new + legacy tokens)"),
    ]
    for r, row in enumerate(data):
        tbl.rows[r].height = Inches(0.5) if r == 0 else Inches(0.7)
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.12); cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.03); cell.margin_bottom = Inches(0.03)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r == 0 else (WHITE if r % 2 else LIGHT)
            p = cell.text_frame.paragraphs[0]
            run = p.add_run(); run.text = val
            f = run.font
            f.size = Pt(11 if r else 10.5); f.bold = (r == 0)
            f.name = CODE if (r and c < 3) else BODY
            f.color.rgb = WHITE if r == 0 else (TEAL if (r and c == 0) else INK)
    # error-code chips under the table
    add_text(s, Inches(0.6), Inches(5.35), Inches(8), Inches(0.3),
             [{"runs": [R("ERROR CODES THAT TELL A STORY", 10.5, True, c=NAVY)]}])
    chips = [("400", AMBER, "already tokenized — don't double-seal"),
             ("401", RED_C, "missing or wrong API key"),
             ("413", AMBER, "text too long (MAX_TEXT_LENGTH)"),
             ("422", AMBER, "malformed request body")]
    cy = Inches(5.7)
    cx = Inches(0.6)
    for code, col, desc in chips:
        box(s, cx, cy, Inches(1.05), Inches(0.42), fill=LIGHT, radius=0.5)
        add_text(s, cx, cy, Inches(1.05), Inches(0.42),
                 [{"runs": [R(code, 13, True, c=col, f=CODE)], "align": PP_ALIGN.CENTER}],
                 anchor=MSO_ANCHOR.MIDDLE)
        cw = 0.09 * len(desc) + 0.35
        add_text(s, cx + Inches(1.15), cy, Inches(cw), Inches(0.42),
                 [{"runs": [R(desc, 10, c=MUTED)]}], anchor=MSO_ANCHOR.MIDDLE)
        cx += Inches(1.15) + Inches(cw) + Inches(0.18)
    # auth side panel
    box(s, Inches(8.95), Inches(1.8), Inches(3.78), Inches(4.6), fill=NAVY, radius=0.08)
    add_text(s, Inches(9.25), Inches(2.05), Inches(3.2), Inches(4.2), [
        {"runs": [R("AUTH", 11, True, c=CYAN)]},
        {"runs": [R("Two ways in", 13.5, True, c=WHITE)], "sb": 8},
        {"runs": [R("X-API-Key: <key>", 10, c=CODEIN, f=CODE)], "sb": 3},
        {"runs": [R("Authorization: Bearer <key>", 10, c=CODEIN, f=CODE)], "sb": 2},
        {"runs": [R("Both sent? X-API-Key wins.", 10, c=CODEIN)], "sb": 4},
        {"runs": [R("Constant-time comparison", 12, True, c=WHITE)], "sb": 14},
        {"runs": [R("hmac.compare_digest — no timing leak; failures get a generic 401 + WWW-Authenticate: ApiKey.", 10, c=CODEIN)], "sb": 3, "line": 1.2},
        {"runs": [R("Zero-downtime rotation", 12, True, c=WHITE)], "sb": 14},
        {"runs": [R("API_KEY accepts a comma-separated list: add the new key, switch clients, drop the old one.", 10, c=CODEIN)], "sb": 3, "line": 1.2},
    ])

RED_C = None  # resolved below at import time
from deck_lib import RED as _RED
RED_C = _RED

# ---------------------------------------------------------------- slide 7
def slide7(prs):
    s = add_slide(prs)
    header(s, "In action", "A real round trip through the service", 7)
    T1 = "9BPBspRbwourQUAvgCJPGCxjcwG50IKKP1XZNLsrgGOCNzgpo6k-pii"
    T2 = "Md-5R6dnT-hn23iq2EOjH45YlRJxMM2dgERnDbOUAFWlrIHim8-3_LWj-pii"
    code_panel(s, Inches(0.6), Inches(1.7), Inches(6.0), Inches(2.45), "① POST /v1/encrypt  —  request", [
        ('{ "text":', None, True),
        ('    "My name is John Smith and my phone is 1-404-468-0678."', CYAN, False),
        ('}', None, True),
    ])
    code_panel(s, Inches(6.73), Inches(1.7), Inches(6.0), Inches(2.45), "② response  —  PII sealed, everything else identical", [
        ('{ "text":', None, True),
        (f'    "My name is {T1[:26]}…', WHITE, False),
        (f'    my phone is {T2[:26]}…', WHITE, False),
        ('    "entity_count": 2,', None, False),
        ('    "detected": { "PERSON": 1, "PHONE_NUMBER": 1 }', GREEN, False),
        ('}', None, True),
    ])
    code_panel(s, Inches(0.6), Inches(4.35), Inches(6.0), Inches(2.45), "③ POST /v1/decrypt  —  the LLM's reply, tokens intact", [
        ('{ "text":', None, True),
        (f'    "Sure! Call {T1[:26]}… at', WHITE, False),
        (f'    {T2[:26]}… today."', WHITE, False),
        ('}', None, True),
    ])
    code_panel(s, Inches(6.73), Inches(4.35), Inches(6.0), Inches(2.45), "④ response  —  PII restored exactly", [
        ('{ "text":', None, True),
        ('    "Sure! Call John Smith at 1-404-468-0678 today.",', GREEN, False),
        ('    "restored_count": 2,', None, False),
        ('    "failed_count": 0', AMBER, False),
        ('}', None, True),
    ])
    add_text(s, Inches(0.6), Inches(6.95), Inches(12), Inches(0.3),
             [{"runs": [R("Round-trip is exact — every PII value comes back identical. The provider saw only opaque tokens.", 11, True, c=TEAL)]}])

# ---------------------------------------------------------------- slide 8
def slide8(prs):
    s = add_slide(prs)
    header(s, "Security posture", "Nine controls, verified", 8)
    items = [
        ("AES-256-GCM, tamper-evident", "Authenticated encryption: a tampered token fails the GCM check and is reported — never silently trusted."),
        ("Constant-time key compare", "API keys checked with hmac.compare_digest; failures get a generic 401 — no timing or fingerprinting."),
        ("400 double-encrypt guard", "Encrypt refuses text that already holds tokens (both formats) — no irreversible double sealing."),
        ("No PII in logs", "Request and response bodies are never logged — only method, path, status, timing, request ID."),
        ("No data loss on failure", "Tokens that can't be decrypted are preserved in the output and counted in failed_count."),
        ("Non-root, pinned deps", "Runs as iguard (uid 10001) in a slim image with every dependency pinned."),
        ("Length cap + docs toggle", "413 on oversized payloads; EXPOSE_DOCS=false turns Swagger off in production."),
        ("Zero-downtime key rotation", "Comma-separated API_KEY list: add the new key, migrate clients, drop the old one."),
        ("Stateless failover", "No database: fresh machine + image + the two keys from your vault = a working replica."),
    ]
    xs = [Inches(0.6), Inches(4.68), Inches(8.76)]
    ys = [Inches(1.75), Inches(3.35), Inches(4.95)]
    for i, (t, b) in enumerate(items):
        x, y = xs[i % 3], ys[i // 3]
        box(s, x, y, Inches(3.93), Inches(1.45), fill=WHITE, line=MUTED, radius=0.09)
        box(s, x + Inches(0.22), y + Inches(0.2), Inches(0.16), Inches(0.16), fill=GREEN, shape=MSO_SHAPE.OVAL)
        add_text(s, x + Inches(0.5), y + Inches(0.13), Inches(3.25), Inches(1.25), [
            {"runs": [R(t, 11.5, True, c=NAVY)]},
            {"runs": [R(b, 9, c=MUTED)], "sb": 2, "line": 1.12},
        ])

# ---------------------------------------------------------------- slide 9
def slide9(prs):
    s = add_slide(prs)
    header(s, "Deployment & ops", "Up in four commands", 9)
    code_panel(s, Inches(0.6), Inches(1.8), Inches(6.1), Inches(4.6), "TERMINAL", [
        ("$ cp .env.example .env", None, True),
        ("# → set CRYPTO_KEY + API_KEY (openssl rand -hex 32)", MUTED, False),
        ("", None, False),
        ("$ docker compose up -d --build", None, True),
        ("$ docker compose ps", None, False),
        ("  identity-guard   Up   (healthy)", GREEN, False),
        ("", None, False),
        ("$ curl -s localhost:8844/health", None, False),
        ('{"service":"identity-guard","status":"ok",…}', CYAN, False),
        ("", None, False),
        ("$ curl -s -X POST localhost:8844/v1/encrypt \\ -H 'X-API-Key: $API_KEY' -d '{\"text\":\"Hi Jane\"}'", None, False),
        ('{"text":"Hi 9BPB…-pii","entity_count":1,…}', GREEN, False),
    ], line_s=8.5)
    box(s, Inches(7.0), Inches(1.8), Inches(5.73), Inches(4.6), fill=WHITE, line=MUTED, radius=0.07)
    bullets = [
        ("One image, one file", "docker-compose.yml maps 8844 → 8000; the image bundles FastAPI, Presidio and the spaCy model."),
        ("Fails fast, heals itself", "Missing CRYPTO_KEY or API_KEY = boot error, not a silent run; Docker healthchecks /health every 30 s."),
        ("Docs on by default", "Swagger at /docs; flip EXPOSE_DOCS=false for production."),
        ("Scale by replicas", "Stateless service — N replicas behind a load balancer, all decrypting the same tokens."),
        ("Runbooks ship with it", "ADMIN_OPS.md: key rotation, failed_count triage, 400/401 spikes, DR and rebuild-from-scratch."),
    ]
    paras = []
    for t, b in bullets:
        paras.append({"runs": [R("▪  ", 12, True, c=TEAL), R(t, 12.5, True, c=NAVY)], "sb": 0 if paras else 6})
        paras.append({"runs": [R(b, 10, c=MUTED)], "sb": 1, "line": 1.15})
    add_text(s, Inches(7.3), Inches(2.1), Inches(5.15), Inches(4.0), paras)

# ---------------------------------------------------------------- slide 10
def slide10(prs):
    s = add_slide(prs, dark=True)
    add_text(s, Inches(0.9), Inches(0.7), Inches(12), Inches(0.3),
             [{"runs": [R("VERIFIED — NOT CLAIMED", 12, True, c=CYAN)]}])
    add_text(s, Inches(0.9), Inches(1.05), Inches(12), Inches(0.7),
             [{"runs": [R("Six checks, all green", 30, True, c=WHITE)]}])
    checks = [
        ("Health", "GET /health → 200 {\"status\":\"ok\"}"),
        ("Encrypt", "emits <payload>-pii — no raw PII left"),
        ("Round trip", "decrypt restores exact text, failed_count 0"),
        ("Auth", "401 on missing or wrong key, both headers"),
        ("Guard", "400 when already-tokenized text is re-sent"),
        ("Compat", "legacy [[PII:…]] tokens still decrypt"),
    ]
    xs = [Inches(0.9), Inches(5.25), Inches(9.6)]
    ys = [Inches(2.35), Inches(3.75)]
    for i, (t, b) in enumerate(checks):
        x, y = xs[i % 3], ys[i // 3]
        box(s, x, y, Inches(3.85), Inches(1.15), fill=NAVY2, radius=0.1)
        add_text(s, x + Inches(0.25), y + Inches(0.15), Inches(3.4), Inches(0.9), [
            {"runs": [R("✓  ", 14, True, c=GREEN), R(t, 13.5, True, c=WHITE)]},
            {"runs": [R(b, 10, c=CODEIN)], "sb": 3},
        ])
    box(s, Inches(0.9), Inches(5.35), Inches(11.53), Inches(1.25), fill=TEAL, radius=0.1)
    add_text(s, Inches(1.25), Inches(5.35), Inches(10.9), Inches(1.25), [
        {"runs": [R("Zero raw PII ever crosses the API boundary into the model provider.", 18, True, c=WHITE)], "line": 1.15},
    ], anchor=MSO_ANCHOR.MIDDLE)

def build(prs):
    for f in (slide6, slide7, slide8, slide9, slide10):
        f(prs)
