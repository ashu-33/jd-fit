"""Scores one resume against one job description and returns structured data.

Unlike main.py (which prints free text), this returns a dict so eval.py can read
the score from a field. It never raises: any failure comes back as {"error": ...}.
"""
import json
import re

MODEL = "claude-haiku-5-5"

PROMPT = """You are a strict hiring manager. Compare the resume to the job description.
Reply with JSON only, no other text, in exactly this shape:
{{"score": <number 0 to 100>,
  "positives": [<3 short strings>],
  "negatives": [<3 short strings>],
  "needs_human_review": "<one short string>"}}

<resume>
{resume}
</resume>

<job>
{jd}
</job>"""

_client = None


def category(score: float) -> str:
    """Above 80 is high, below 40 is low, 40 to 80 inclusive is medium."""
    if score > 80:
        return "high"
    if score < 40:
        return "low"
    return "medium"


def parse_reply(text: str) -> dict:
    """Pull the JSON object out of the reply and check the score is a number 0-100."""
    match = re.search(r"\{.*\}", text, re.DOTALL)  # tolerate ```json fences or stray text
    if not match:
        return {"error": "no JSON found in reply"}
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as e:
        return {"error": f"invalid JSON: {e}"}
    score = data.get("score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return {"error": f"score missing or not a number: {score!r}"}
    if not 0 <= score <= 100:
        return {"error": f"score out of range: {score}"}
    data["category"] = category(score)
    return data


def score_pair(resume: str, jd: str) -> dict:
    """Call the model once. Returns the parsed dict, or {"error": "..."}."""
    global _client
    try:
        if _client is None:
            from dotenv import load_dotenv
            from anthropic import Anthropic

            load_dotenv()
            _client = Anthropic()
        msg = _client.messages.create(
            model=MODEL,
            max_tokens=1000,
            messages=[{"role": "user", "content": PROMPT.format(resume=resume, jd=jd)}],
        )
        text = "\n".join(b.text for b in msg.content if b.type == "text")
    except Exception as e:  # network, auth, rate limit, etc.
        return {"error": f"LLM call failed: {type(e).__name__}: {e}"}
    return parse_reply(text)
