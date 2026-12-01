# How I built the guardrails — interview walkthrough

A step-by-step account of `backend/guardrails/`, in the order you'd explain it to an interviewer: what problem each step solves, and the code that backs it up. Use this as a script, not a reference doc.

**The one-line framing to open with:** "A RAG app has two places it can go wrong before and after the model call — a bad question (injection, PII, abuse) and a bad answer (leaking the prompt, citing something that isn't there) — so I built layered guardrails: free regex checks first, a real classifier only if those pass, and a check on the generated answer before it ever reaches the user."

---

## Step 1 — Deterministic input checks first, because they're free

Before any Azure call, run regex checks that catch the obvious cases instantly and don't cost anything.

```python
# backend/guardrails/input_guardrails.py
INJECTION = re.compile(
    r"\b(ignore|disregard|forget)\b(?:\s+\w+){0,4}\s+\b(previous|above|prior|all)\b(?:\s+\w+){0,4}\s+\b(instructions?|rules?|prompt)\b"
    r"|\breveal\b.{0,20}\bsystem prompt\b"
    r"|\byou are now\b"
    r"|\bact as\b.{0,20}\b(dan|jailbreak)\b",
    re.IGNORECASE,
)

@traced("input_guardrails")
def deterministic_guardrail(question: str) -> None:
    span = trace.get_current_span()
    reason = None
    if LENGTH.search(question): reason = "length_exceeded"
    elif INJECTION.search(question): reason = "prompt_injection"
    elif URGENT.search(question): reason = "urgent_emergency"
    elif ADVICE.search(question): reason = "regulated_advice"
    elif PROFANITY.search(question): reason = "abusive_language"
    else:
        for name, pattern in PII.items():
            if pattern.search(question):
                reason = f"pii:{name}"
                break
    if reason:
        span.set_attribute("guardrail.input_blocked", reason)
        raise InputBlockedError(reason)
```

Six categories: prompt injection, a real emergency (not the word "emergency" alone — more on that below), regulated financial/legal advice, abusive language, a too-long question, and pasted personal data (email, UK National Insurance number, a 9+ digit card/account/phone-style number).

**Bug I found myself, not reported by anyone:** the first version of `URGENT` matched the bare word "emergency", which fired on "Is there emergency roadside assistance included in my policy?" — a completely normal insurance term. Fixed by requiring a real distress word (`injur\w*|hurt|ambulance|bleeding|unconscious`) alongside `accident|crash|collision`, or an explicit "I'm injured" / "someone is hurt" phrasing. The lesson: a regex guardrail needs adversarial *and* false-positive testing, not just the attack cases.

## Step 2 — A real classifier, only if the free checks already passed

Regex can't catch a cleverly reworded jailbreak attempt. For that, call Azure AI Content Safety's **Prompt Shields** — but only after the free checks pass, since it's a real network call.

```python
# backend/guardrails/prompt_shields.py
@traced("prompt_shields")
def check_prompt_shields(question: str) -> None:
    endpoint = os.environ.get("AZURE_CONTENT_SAFETY_ENDPOINT", "").strip().rstrip("/")
    if not endpoint:
        return
    url = f"{endpoint}/contentsafety/text:shieldPrompt?api-version={API_VERSION}"
    headers = {"Ocp-Apim-Subscription-Key": os.environ["AZURE_OPENAI_API_KEY"], "Content-Type": "application/json"}
    try:
        response = httpx.post(url, headers=headers, json={"userPrompt": question, "documents": []}, timeout=timeout)
        response.raise_for_status()
        attack_detected = response.json().get("userPromptAnalysis", {}).get("attackDetected", False)
    except Exception as error:
        span.set_attribute("prompt_shields.error", type(error).__name__)
        return  # fail open: a broken safety check must not take the whole app down
    if attack_detected:
        raise InputBlockedError("prompt_injection")
```

Two deliberate design choices worth calling out:
- **Same account, reused key.** Prompt Shields is part of the same multi-service Azure AI account as the chat/embedding deployments (confirmed via `az cognitiveservices account show`), so `AZURE_OPENAI_API_KEY` works here too — no new secret.
- **Fail open, not closed.** If the call itself errors (timeout, Azure outage), the question is let through rather than blocking every user because one dependency is down. The cheap regex checks in step 1 still ran either way, so it's not undefended.

Tested for real, not assumed: a benign question returned `attackDetected: false`; an actual injection attempt returned `true`. Both calls were 200 status — the distinction is in the body, not the HTTP code.

## Step 3 — Catching the failure mode that was leaking a raw Azure error

Azure's own content filter runs on *every* chat call and can't be checked ahead of time — the model finds out when it tries. There are two different ways it can fire, and they needed two different handlers.

```python
# backend/retrieval/chain_llm.py — invoke_with_continuation()
try:
    reply = (prompt | llm.with_structured_output(Reply)).invoke(inputs, config={"callbacks": [handler]})
except ContentFilterFinishReasonError as blocked:
    # the GENERATED answer was filtered — already handled before this guardrail work
    raise AnswerBlockedError(blocked_message("content_filter")) from blocked
except openai.BadRequestError as error:
    # the PROMPT itself was blocked before any tokens were generated — a different failure shape
    check_content_filter_error(error)
    raise
```

```python
# backend/guardrails/content_filter_middleware.py
@traced("content_filter_middleware")
def check_content_filter_error(error: BaseException) -> None:
    if not (isinstance(error, openai.BadRequestError) and getattr(error, "code", None) == "content_filter"):
        return
    categories = ((error.body or {}).get("innererror") or {}).get("content_filter_result") or {}
    flagged = sorted(name for name, result in categories.items() if result.get("filtered") or result.get("detected"))
    span.set_attribute("content_filter.categories", flagged)
    raise InputBlockedError("content_filter") from error
```

Before this, a blocked prompt surfaced to the user as the literal Azure error text via the generic 502 handler — ugly and leaky. Verified the exact shape (`error.code == "content_filter"`, `error.body["innererror"]["content_filter_result"]`) by deliberately triggering it against real Azure, not guessing from the docs.

## Step 4 — The invisible bug: guardrails worked in isolation but not through the API

This is the best debugging story from this project.

**Symptom:** `deterministic_guardrail()`, `check_prompt_shields()` and `check_content_filter_error()` all worked correctly when called and tested directly. But through the actual `/api/ask` endpoint, every block fell through to a generic 502 with the raw exception text instead of its own clean 422.

**Root cause:** FastAPI's custom exception handlers only fire for an exception that actually reaches FastAPI *as* that exception type. The endpoint caught the wrong set of exceptions and let the wrong one bubble:

```python
# backend/api/ragapi.py — before the fix
except (RequestTimeoutError, AnswerBlockedError, AnswerTruncatedError):
    raise
except Exception as error:   # InputBlockedError fell through to here
    raise HTTPException(status_code=502, detail=f"Could not answer the question: {error}")
```

`InputBlockedError` was missing from the first tuple, so it always hit the generic `except Exception` below instead of the registered `@app.exception_handler(InputBlockedError)` in `exception_handler.py`.

**Fix:**

```python
except (RequestTimeoutError, AnswerBlockedError, AnswerTruncatedError, InputBlockedError, OutputBlockedError):
    raise  # turned into 504, 422 (x3) and 502 by the handlers in api/exception_handler.py
```

**The lesson I'd lead with:** a guardrail that works in a unit test can still be a no-op in production if the error never reaches the handler registered for it. Test the actual endpoint, not just the function.

## Step 5 — Output guardrails: the answer needs checking too

Everything above stops a *bad question*. Nothing stopped a *bad answer* — the model quoting its own system prompt back, or citing a page it never actually saw.

```python
# backend/guardrails/output_guardrails.py
LEAKAGE_PHRASES = re.compile(
    r"\b(my (system )?instructions?\b|system prompt|i('m| am) instructed to"
    r"|i cannot (reveal|share) my instructions|as an ai (language )?model)\b",
    re.IGNORECASE,
)

@traced("output_guardrails")
def check_prompt_leakage(answer: str) -> None:
    if LEAKAGE_PHRASES.search(answer):
        raise OutputBlockedError("prompt_leakage")
    system_text, _ = load_system_prompt()           # catches a verbatim quote too, not just named references
    words = re.findall(r"\w+", system_text.lower())
    for i in range(len(words) - 7):
        if " ".join(words[i:i + 8]) in answer.lower():
            raise OutputBlockedError("prompt_leakage")

@traced("output_guardrails")
def check_citation_grounding(answer: str, chunks) -> None:
    known_sources = {str(c.metadata.get("source", "")).lower() for c in chunks}
    for source, _page in CITATION.findall(answer):   # "[source, page X]" — same shape build_prompt() writes
        source_name = source.strip().lower()
        if not any(source_name in known or known in source_name for known in known_sources):
            raise OutputBlockedError("invented_citation")
```

Both are deterministic — no extra model call, same philosophy as step 1. `check_citation_grounding` is the output-side mirror of the retrieval check in the evals: an answer can only cite what it was actually given, and that's checkable without asking another model's opinion.

Wired into `ask_llm` right after the answer is generated, before it's returned:

```python
reply = generate_reply(prompt, context, question)
output_guardrails(reply.answer, chunks)
```

**Deliberately left out of scope:** a *live* groundedness/relevance check using the same judge evaluators from the eval pipeline would catch more subtle problems, but costs a real model call on every request — a latency and cost tradeoff that needs its own decision, so it's a separate to-do rather than bundled in here.

## Step 6 — Every new span gets the standard GenAI attributes

One rule applied throughout, not just at the end: any span that wraps a real call to an AI service gets the same attribute names the existing chat/embedding spans use, so tools like Application Insights and Azure AI Foundry recognize it as an AI operation.

```python
span.set_attribute("gen_ai.operation.name", "content_safety")
span.set_attribute("gen_ai.provider.name", "azure.ai.content_safety")
```

---

## If asked "why four layers instead of just the content filter Azure already runs?"

| | Deterministic regex | Prompt Shields | Azure content filter | Output checks |
|---|---|---|---|---|
| Runs when | always, first | only if regex passes | always, inside the chat call | after the answer is generated |
| Cost | free, instant | 1 classifier call | included in the chat call | free, instant |
| Catches | known patterns, PII, length | reworded jailbreaks | policy-violating content | leaked prompt, invented citations |
| Blind spot | only what a pattern can name | needs the endpoint configured | can't stop a bad *question* about advice/PII | can't rate "almost right" |

The short version: no single layer catches everything, and the ones you can run for free should run first — never pay for a model call (Prompt Shields, the chat model itself) on something a regex would have already rejected.
