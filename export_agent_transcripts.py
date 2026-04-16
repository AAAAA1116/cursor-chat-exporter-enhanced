import re
from datetime import datetime
from pathlib import Path


def sanitize_filename(filename):
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    filename = " ".join(filename.split())
    return filename.strip() or "untitled"


def parse_transcript(text):
    lines = text.splitlines()
    turns = []
    role = None
    buffer = []

    def flush():
        nonlocal buffer, role
        if role and buffer:
            content = "\n".join(buffer).strip()
            if content:
                content = content.replace("<user_query>", "").replace("</user_query>", "").strip()
                turns.append((role, content))
        buffer = []

    for line in lines:
        if line.strip() == "user:":
            flush()
            role = "User"
            continue
        if line.strip() == "assistant:":
            flush()
            role = "Assistant"
            continue
        if role:
            buffer.append(line)

    flush()
    return turns


def infer_title(turns):
    for role, content in turns:
        if role == "User" and content:
            first = content.splitlines()[0].strip()
            return sanitize_filename(first[:60])
    return "untitled_dialog"


def extract_project_id(src_file):
    parts = src_file.parts
    if "projects" in parts:
        i = parts.index("projects")
        if i + 1 < len(parts):
            return parts[i + 1]
    return "unknown_project"


def export_transcript_file(src_file, out_dir):
    raw = src_file.read_text(encoding="utf-8", errors="ignore")
    turns = parse_transcript(raw)
    if not turns:
        return None

    title = infer_title(turns)
    timestamp = datetime.fromtimestamp(src_file.stat().st_mtime).strftime("%Y-%m-%d_%H-%M")
    out_name = f"{timestamp}_{title}.md"
    out_path = out_dir / out_name

    suffix = 1
    while out_path.exists():
        out_name = f"{timestamp}_{title}_{suffix}.md"
        out_path = out_dir / out_name
        suffix += 1

    project_id = extract_project_id(src_file)
    with out_path.open("w", encoding="utf-8") as f:
        f.write(f"# {title}\n\n")
        f.write(f"Project: `{project_id}`\n\n")
        f.write(f"Source: `{src_file}`\n\n")
        for role, content in turns:
            f.write(f"## {role}\n\n{content}\n\n")
        f.write("## Raw Transcript\n\n")
        f.write("```text\n")
        f.write(raw)
        if not raw.endswith("\n"):
            f.write("\n")
        f.write("```\n")

    return out_path


def main():
    projects_root = Path.home() / ".cursor" / "projects"
    output_dir = Path.cwd() / "cursor_dialogs"
    output_dir.mkdir(exist_ok=True)

    if not projects_root.exists():
        print(f"[ERROR] projects dir not found: {projects_root}")
        return

    files = []
    for ext in ("*.txt", "*.jsonl"):
        files.extend(projects_root.glob(f"*/agent-transcripts/{ext}"))
    files = sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        print("[INFO] no transcript files found")
        return

    exported = []
    for file in files:
        path = export_transcript_file(file, output_dir)
        if path:
            exported.append(path)

    print(f"[OK] exported {len(exported)} dialogue files")
    print(f"[DIR] {output_dir}")
    for p in exported[:10]:
        print(f"- {p.name}")


if __name__ == "__main__":
    main()
