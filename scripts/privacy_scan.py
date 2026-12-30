"""Scan every publishable file and the Git metadata for private data. Exit 1 on any finding."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED_EMAILS = {"321110834+tahreemfatimaTF@users.noreply.github.com", "noreply@anthropic.com",
                  "noreply@github.com", "git@github.com"}
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "github.com", "ollama.com", "www.python.org",
                 "192.0.2.1"}  # Reserved for documentation (RFC 5737)
TEXT_TYPES = {".py", ".md", ".json", ".yml", ".html", ".css", ".js", ".txt"}
TEXT_NAMES = {".gitignore", ".gitattributes", "LICENSE"}
NOT_TICKETS = {"UTF", "SHA", "ISO", "GPT", "CVE"}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL = re.compile(r"(?:https?|ssh|ftp)://(?:[^\s/@]+@)?([\w.-]+)", re.I)
TICKET = re.compile(r"(?<!-)\b([A-Z][A-Z0-9]{1,9})-\d+\b")
PATTERNS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    "access token": re.compile(r"\b(?:gh[pousr]_\w{20,}|github_pat_\w{20,}|AKIA[A-Z0-9]{16}|sk-[\w-]{20,}|xox[abprs]-[\w-]{10,})"),
    "assigned credential": re.compile(r"(?:password|passwd|secret|api_?key|token)[\"']?\s*[:=]\s*[\"'][^\"'\s]{6,}", re.I),
    "user folder path": re.compile(r"(?:[A-Z]:[\\/]+Users[\\/]+|/home/|/Users/|/c/Users/)\w+", re.I),
    "private network address": re.compile(r"\b(?:10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b"),
    "internal host name": re.compile(r"\b[\w-]+\.(?:corp|internal|intranet|lan)\b", re.I),
}


def scan_text(text):
    """Return a list of (kind, matched text)."""
    found = [("email", m) for m in EMAIL.findall(text) if m not in ALLOWED_EMAILS]
    found += [("URL host", h) for h in URL.findall(text) if h.lower() not in ALLOWED_HOSTS]
    found += [("ticket key", m.group(0)) for m in TICKET.finditer(text) if m.group(1) not in NOT_TICKETS]
    for kind, pattern in PATTERNS.items():
        found += [(kind, m.group(0)) for m in pattern.finditer(text)]
    return found


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8", "replace")


def main():
    findings = []
    names = [n for n in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0") if n]
    for name in names:
        path = ROOT / name
        if not path.is_file():
            continue
        findings += [(name, *f) for f in scan_text(name)]
        if path.suffix not in TEXT_TYPES and path.name not in TEXT_NAMES:
            findings.append((name, "unreviewed file type", path.suffix or path.name))
            continue
        findings += [(name, *f) for f in scan_text(path.read_text(encoding="utf-8"))]

    commits = int(git("rev-list", "--all", "--count") or 0)
    if commits:
        metadata = git("log", "--all", "--format=%an <%ae>%n%cn <%ce>%n%B%n%D")
        findings += [("git metadata", *f) for f in scan_text(metadata)]
        findings += [("git history", *f) for f in scan_text(git("log", "--all", "-p", "--format="))]
    findings += [("git local config", *f) for f in scan_text(git("config", "--local", "--list"))]

    for where, kind, match in sorted(set(findings)):
        # Mask the match so the scan output does not leak it into CI logs.
        print(f"FINDING {where}: {kind}: {match[:3]}***")
    print(f"Scanned {len(names)} files, {commits} commits and local Git config: {len(set(findings))} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
