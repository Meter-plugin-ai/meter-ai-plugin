#!/usr/bin/env python3
"""Create bounded archives from reviewed public files; never archive the checkout wholesale."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output-dir", type=Path, default=root / "dist")
parser.add_argument("--chatgpt-name", default="meter-openai", help="Existing publisher plugin name; keep its identity on updates")
args = parser.parse_args()
if len(args.chatgpt_name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.chatgpt_name):
    parser.error("--chatgpt-name must be a lowercase plugin slug")
subprocess.run([sys.executable, str(root / "scripts/build-openai-package.py"), "--check"], check=True)
subprocess.run([sys.executable, str(root / "scripts/validate-package.py")], check=True)
version = json.loads((root / ".claude-plugin/plugin.json").read_text())["version"]
out = args.output_dir.resolve()
out.mkdir(parents=True, exist_ok=True)
openai = root / "plugins/meter"
codex_files = {str(p.relative_to(openai)): p for p in openai.rglob("*") if p.is_file()}
# Keep the standalone skill archive for clients that accept skills only.
skill_root = openai / "skills/meter"
skills_files = {str(p.relative_to(skill_root)): p for p in skill_root.rglob("*") if p.is_file()}
if (root / "LICENSE").is_file():
    skills_files["LICENSE"] = root / "LICENSE"
# The generated package already identifies the public skills, assets and shared guides.
claude_files = {name: root / name for name in codex_files if name.startswith(("skills/", "assets/", "docs/"))}
for name in (".claude-plugin/plugin.json", ".mcp.json", "README.md", "NOTICE", "SECURITY.md", "chatgpt-app-submission.json",
             "docs/openai-package.md", "docs/openai-review-findings.md", "docs/openai-submission.md", "docs/reviewer-guide.md"):
    claude_files[name] = root / name
if (root / "LICENSE").is_file():
    claude_files["LICENSE"] = root / "LICENSE"
# Root README links to the generated package; include that public package, never .git or private files.
for name, p in codex_files.items():
    claude_files["plugins/meter/" + name] = p


def chatgpt_manifests():
    # Keep both formats in the public upload without changing the Codex marketplace.
    legacy = json.loads(codex_files[".codex-plugin/plugin.json"].read_bytes())
    legacy["name"] = args.chatgpt_name
    ext = legacy["extensions"]["com.openai"]
    if legacy.get("apps") is not None or ext.get("apps") is not None or ".app.json" in codex_files:
        raise ValueError("App bindings cannot be included in a public upload")
    portable = {"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
                **{k: v for k, v in legacy.items() if k not in ("skills", "mcpServers", "interface", "extensions")},
                "extensions": {"com.openai": {**ext, "interface": legacy["interface"]}}}
    servers = json.loads(codex_files[".mcp.json"].read_bytes())["mcpServers"]
    # validate-package.py has already checked the source transports and HTTPS URLs.
    mcp = {"$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
           "mcpServers": {name: {"type": "streamable-http", "url": srv["url"]} for name, srv in servers.items()}}
    docs = {".codex-plugin/plugin.json": legacy, "plugin.json": portable, "mcp.json": mcp}
    return {name: (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode() for name, doc in docs.items()}


hashes = {}
for label, files in (("codex", codex_files), ("chatgpt", codex_files), ("openai-skills", skills_files), ("claude", claude_files)):
    archive = out / f"meter-{label}-{version}.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        if any(path.resolve() != path for path in files.values()):
            raise ValueError("Symlinks are not accepted in release archives")
        generated = chatgpt_manifests() if label == "chatgpt" else {}
        for name in sorted(files.keys() | generated.keys()):
            content = generated[name] if name in generated else files[name].read_bytes()
            info = zipfile.ZipInfo(name, (2026, 9, 7, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        if label == "openai-skills":
            assert "SKILL.md" in z.namelist(), "Portal upload requires a skill at the archive root"
            assert set(z.namelist()) == set(skills_files)
            for name, source in skills_files.items():
                assert z.read(name) == source.read_bytes(), (name, "skill content changed during packaging")
    hashes[archive.name] = hashlib.sha256(archive.read_bytes()).hexdigest()
(out / "SHA256SUMS").write_text("".join(f"{digest}  {name}\n" for name, digest in hashes.items()))
print(json.dumps(hashes, indent=2))
