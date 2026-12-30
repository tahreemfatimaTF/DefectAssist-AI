"""Command line: python -m defectassist serve | report NOTES_FILE"""
import argparse
import json
import sys
from pathlib import Path

from . import core, ollama
from .server import make_server


def main():
    parser = argparse.ArgumentParser(prog="defectassist")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="start the local dashboard")
    serve.add_argument("--port", type=int, default=8765)
    report = sub.add_parser("report", help="convert a text file of notes")
    report.add_argument("notes_file", type=Path)
    report.add_argument("--format", choices=["markdown", "json"], default="markdown")
    args = parser.parse_args()

    if args.command == "serve":
        server = make_server(args.port)
        print(f"DefectAssist AI: http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        return
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        result, _ = core.generate(args.notes_file.read_text(encoding="utf-8"))
    except (OSError, ValueError, ollama.ModelError) as exc:
        sys.exit(f"Error: {exc}")
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.format == "json" else core.to_markdown(result))


if __name__ == "__main__":
    main()
