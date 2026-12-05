import sys
from pathlib import Path
from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()                 # puts ANTHROPIC_API_KEY into the environment
client = Anthropic()          # the SDK reads the key from there

def read(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"File not found: {p.resolve()}")
    return p.read_text()

def score(resume: str, jd: str) -> str:
    prompt = (
        "You are a strict hiring manager. Compare the resume to the job description.\n"
        "Reply with: a fit score from 0 to 100, the top 3 matches, and the top 3 gaps.\n\n"
        f"<resume>\n{resume}\n</resume>\n\n<job>\n{jd}\n</job>"
    )
    msg = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
    text_parts = [block.text for block in msg.content if block.type == "text"]
    return "\n".join(text_parts)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python main.py <resume.txt> <job.txt>")
    print(score(read(sys.argv[1]), read(sys.argv[2])))