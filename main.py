import os
from dotenv import load_dotenv
from rich import print

version = 1.0
load_dotenv()  # reads .env into environment variables

name = os.getenv("APP_NAME")
key = os.getenv("FAKE_API_KEY")

if not key:
    raise SystemExit("Missing FAKE_API_KEY. Did you create .env?")

print(f"[bold green]{name}[/] is running in VERSION B. Key ends in ...{key[-3:]}")
print("Good Bye")