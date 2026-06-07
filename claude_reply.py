import subprocess

CLAUDE_CMD = r"C:\Users\Asus\AppData\Roaming\npm\claude.cmd"


def generate_reply(sender: str, subject: str, email_body: str) -> str:
    prompt = f"""You are an AI assistant writing an email reply on behalf of the account owner.
Below, between the markers, is a real email that was received. Write a professional,
concise reply to it. Output ONLY the reply body text — no subject line, no headers,
no preamble, no explanation. Sign off as "AI Assistant".

===EMAIL FROM: {sender}===
===SUBJECT: {subject}===
===BODY START===
{email_body}
===BODY END===

Now write the reply body:"""

    # Pass the prompt via stdin, not as an argv string: with shell=True on Windows
    # a multi-line argument gets truncated at the first newline by cmd.exe.
    result = subprocess.run(
        [CLAUDE_CMD, "-p"],
        input=prompt,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=True,
    )

    if result.returncode != 0:
        raise RuntimeError(f"Claude CLI error: {(result.stderr or '').strip()}")

    return (result.stdout or "").strip()
