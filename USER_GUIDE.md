# Identity Guard — User Guide (for developers)

This guide shows you how to use Identity Guard from your own application:
encrypt text before sending it to an LLM, then decrypt the LLM's reply.

**Base URL:** `http://<host>:8844`
**Auth header:** `X-API-Key: <your-key>` (or `Authorization: Bearer <your-key>`)

---

## 1. The two-call pattern

```
 your app                 Identity Guard                  LLM provider
    │                          │                               │
    │  POST /v1/encrypt  ────► │  (PII → encrypted tokens)     │
    │ ◄──── sanitized text ─── │                               │
    │                          │                               │
    │  POST sanitized text  ─────────────────────────────────► │
    │ ◄──── reply w/ tokens ─────────────────────────────────── │
    │                          │                               │
    │  POST /v1/decrypt  ────► │  (tokens → original PII)      │
    │ ◄──── final answer ───── │                               │
```

The rule that makes this safe: **only ever send the output of `/v1/encrypt`
to the LLM provider** — never the original text.

## 2. Encrypt — `POST /v1/encrypt`

Replaces every detected PII entity with an encrypted token.

**Request**

```json
{
  "text": "My name is John Smith and my phone is 1-404-468-0678. My SSN is 257-01-9529.",
  "min_score": 0.8
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `text` | string | ✅ | The text to sanitize (1 – 1,000,000 chars by default) |
| `min_score` | float 0–1 | – | Detection confidence override for this call (default: service `MIN_SCORE`, 0.5). Raise it (e.g. `0.9`) to reduce false positives; lower it (e.g. `0.1`) to catch more PII |

**Response `200`**

```json
{
  "text": "My name is zG1…-pii and my phone is Qw3…-pii. My SSN is Rt8…-pii.",
  "entity_count": 3,
  "detected": { "PERSON": 1, "PHONE_NUMBER": 1, "US_SSN": 1 }
}
```

The output text is **identical to the input except for the PII spans** —
punctuation, spacing and non-PII words are untouched.

**Errors:** `400` input already contains PII tokens · `401` bad/missing API key · `413` text too long · `422` invalid body.

### curl

```bash
curl -s http://localhost:8844/v1/encrypt \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $IG_API_KEY" \
  -d '{"text": "My name is John Smith and my phone is 1-404-468-0678."}'
```

### Python (requests)

```python
import requests

IG = "http://localhost:8844"
HEADERS = {"X-API-Key": "<your-api-key>", "Content-Type": "application/json"}

r = requests.post(f"{IG}/v1/encrypt", headers=HEADERS,
                  json={"text": "Call John Smith at 1-404-468-0678 today."})
r.raise_for_status()
sanitized = r.json()["text"]
# -> "Call zG1…-pii at Qw3…-pii today."
```

## 3. Decrypt — `POST /v1/decrypt`

Restores every `…-pii` token to its original value (legacy
`[[PII:TYPE:payload]]` tokens are still accepted).

**Request**

```json
{
  "text": "Sure! Call zG1…-pii at Qw3…-pii today."
}
```

**Response `200`**

```json
{
  "text": "Sure! Call John Smith at 1-404-468-0678 today.",
  "restored_count": 2,
  "failed_count": 0
}
```

- `restored_count` — tokens successfully decrypted.
- `failed_count` — tokens that could not be decrypted (wrong `CRYPTO_KEY` or
  corruption). **They are left in the output unchanged**, so no data is lost.
  Investigate if it is ever > 0 (see error table below).

### Python (requests)

```python
r = requests.post(f"{IG}/v1/decrypt", headers=HEADERS,
                  json={"text": llm_reply})
r.raise_for_status()
final = r.json()["text"]
```

## 4. Complete integration example

```python
import os
import requests

IG = os.environ.get("IDENTITY_GUARD_URL", "http://localhost:8844")
KEY = os.environ["IDENTITY_GUARD_API_KEY"]
H = {"X-API-Key": KEY, "Content-Type": "application/json"}

def guard_out(text: str) -> str:
    """Text -> PII-encrypted text, safe to send to any LLM provider."""
    r = requests.post(f"{IG}/v1/encrypt", headers=H, json={"text": text})
    r.raise_for_status()
    return r.json()["text"]

def guard_in(text: str) -> str:
    """LLM reply with PII tokens -> original PII restored."""
    r = requests.post(f"{IG}/v1/decrypt", headers=H, json={"text": text})
    r.raise_for_status()
    body = r.json()
    if body["failed_count"]:
        raise RuntimeError(f"{body['failed_count']} PII token(s) failed to decrypt")
    return body["text"]

# --- usage ---------------------------------------------------------------
user_question = "Summarize my call with John Smith (1-404-468-0678) about my SSN 257-01-9529."

safe = guard_out(user_question)          # tokens, no raw PII
llm_reply = call_your_llm(safe)          # your existing LLM client — unchanged
answer = guard_in(llm_reply)             # PII restored for your end user
print(answer)
```

## 5. What counts as PII (detected entities)

By default, these Presidio entity types are detected and sealed:

`PERSON` · `US_SSN` · `LOCATION` · `PHONE_NUMBER` · `EMAIL_ADDRESS` ·
`CREDIT_CARD` · `CRYPTO` (crypto wallet addresses) · `IBAN_CODE` ·
`IP_ADDRESS` · `MAC_ADDRESS`

The list is server-configured (`PII_ENTITIES`).

Detection is English-language NLP (spaCy + regex recognizers). Expect:

- **Most values are caught deterministically** (SSN, email, phone, IBAN,
  credit card, IP, MAC, crypto addresses — regex-based, high precision).
- **Names/locations rely on NLP context** — confidence varies; tune with
  `min_score` per request.
- Detection is *best effort*: it is a strong filter, not a guarantee. If a
  value isn't detected, it passes through as-is.

## 6. Token anatomy (useful when debugging)

```
zG1hV2x8qA…  -  pii
└──────┬──────┘  └── literal suffix marking the string as a token
       └── AES-256-GCM payload (urlsafe base64, no padding, ≥ 39 chars):
            12-byte nonce || ciphertext || 16-byte auth tag
```

The entity type is **not** inside the token — it is reported in the
`detected` map of the encrypt response (e.g. `{"PERSON": 1}`).

- Tokens are **self-contained** — you can store, forward or log them without
  state on the server side.
- The same PII value encrypts to a **different token each time** (fresh
  nonce), so token equality is not a reliable PII-equality check.
- Decryption is **type-agnostic** and only needs the shared `CRYPTO_KEY`.
- **Keep tokens as standalone words** — don't merge them into a longer
  identifier (e.g. `abc123zG1…-pii`), or the service will not recognize them.
- **Legacy format:** `[[PII:PERSON:zG1hV2x8qA…]]` tokens from earlier
  versions still decrypt, but new encrypt output always uses `…-pii`.

## 7. Error reference

| HTTP | Meaning | What to do |
|---|---|---|
| `400` | Encrypt input already contains PII tokens | Decrypt first, or send the original text |
| `401` | API key missing/invalid | Check `X-API-Key` header and your key |
| `413` | Text longer than `MAX_TEXT_LENGTH` | Split the payload or ask admin to raise the limit |
| `422` | Malformed JSON body / bad field (e.g. `min_score` outside 0–1) | See the `detail` array in the response for the exact field |
| `200` + `failed_count > 0` | Some tokens can't be decrypted | Tokens were made with a different `CRYPTO_KEY`; contact your admin. Tokens are preserved in the output |

## 8. Good practices

1. **Encrypt at the edge of your LLM call** — right before you send the
   prompt, right after you receive the completion.
2. **Don't retry encrypt on already-encrypted text** — the service rejects
   it (`400`) to prevent double-encryption.
3. **Treat the tokens as sensitive** — they are reversible with the key.
4. **Watch `failed_count`** — alert if it is non-zero.
5. **Keep your API key server-side** — never embed it in client-side code.
