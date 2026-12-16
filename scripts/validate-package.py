#!/usr/bin/env python3
"""Validate distribution integrity without credentials or network access."""
from pathlib import Path
import json
import re
from urllib.parse import urlsplit

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / ".claude-plugin/plugin.json").read_text())
marketplace = json.loads((root / ".claude-plugin/marketplace.json").read_text())
mcp = json.loads((root / ".mcp.json").read_text())
assert manifest["name"] == "meter"
assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"])
assert json.loads((root / "skills/meter/references/package-version.json").read_text()) == {
    "schema_version": 1, "package": "meter@meter-public", "version": manifest["version"]}
assert marketplace["plugins"][0]["source"] == "./"
assert marketplace["plugins"][0]["name"] == manifest["name"]
assert set(mcp["mcpServers"]) == {manifest["name"]}, "only the documented METER connection is shipped"
for server in mcp["mcpServers"].values():
    endpoint = urlsplit(server["url"])
    assert server["type"] == "http" and server["url"] in (root / "skills/meter/SKILL.md").read_text()
    assert endpoint.scheme == "https" and endpoint.hostname and not endpoint.username and not endpoint.password
    assert not endpoint.query and not endpoint.fragment and set(server) == {"type", "url"}
assert mcp["mcpServers"] and mcp == json.loads((root / "plugins/meter/.mcp.json").read_text())
assert not any((root / name).exists() for name in ["hooks", "node_modules", "src", ".env"])
for path in root.rglob("*.md"):
    if ".git" in path.parts:
        continue
    text = path.read_text()
    for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
        if "://" in target or target.startswith("#"):
            continue
        linked = (path.parent / target.split("#")[0]).resolve()
        assert linked.is_relative_to(root), (path, target, "outside package")
        assert linked.exists(), (path, target, "missing reference")
    assert not re.search(r"localhost|userKey|user_key|\b[a-z0-9]+(?:-[a-z0-9]+)*-cluster\b|ClickHouse|OpenFGA|LiteLLM", text), path
openai_market = json.loads((root / ".agents/plugins/marketplace.json").read_text())
assert openai_market["name"] == "meter-public"
entry = openai_market["plugins"][0]
assert entry["source"] == {"source": "local", "path": "./plugins/meter"}
assert entry["policy"] == {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}
openai_manifest = json.loads((root / "plugins/meter/.codex-plugin/plugin.json").read_text())
assert openai_manifest["version"] == manifest["version"]
catalog = json.loads((root / "skills/meter/references/planning-operations.json").read_text())
operations = catalog["operations"]
effects = {op["tool"]: op["effect"] for op in operations}
effects[catalog["status_tool"]["tool"]] = catalog["status_tool"]["effect"]
assert len(effects) == len(operations) + 1, "duplicate tool names in the operation catalog"
assert set(effects.values()) <= set(catalog["effects"]), "operation effect without a documented meaning"
# Write capability is declared exactly when the catalog contains a non-read operation.
capabilities = openai_manifest["interface"]["capabilities"]
assert "Read" in capabilities
assert ("Write" in capabilities) == any(e != "read" for e in effects.values()), capabilities
assert openai_manifest["mcpServers"] == "./.mcp.json"
interface = openai_manifest["interface"]
assert interface["developerName"] == "METER"
assert interface["websiteURL"] == manifest["homepage"]
for field in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
    assert interface[field].startswith("https://"), (field, "required listing URL")
assert 0 < len(interface["shortDescription"]) <= 30
assert 0 < len(interface["longDescription"]) <= 4000
for field in ("logo", "composerIcon"):
    image = root / "plugins/meter" / interface[field]
    assert image.is_file() and image.stat().st_size <= 5 * 1024 * 1024, field
submission = json.loads((root / "chatgpt-app-submission.json").read_text())
# A write can clear results. Neither this warning nor the operation type
# alone determines whether the server asks for a second confirmation.
assert set(submission["tools"]) == {"meter-" + name for name in effects}, "submission tools differ from the catalog"
for op in [catalog["status_tool"], *operations]:
    name, effect = op["tool"], op["effect"]
    hints = submission["tools"]["meter-" + name]["annotations"]
    assert hints == {"readOnlyHint": effect == "read", "destructiveHint": op["destructive_hint"],
                     "openWorldHint": effect == "external"}, (name, effect, hints)
assert submission["test_cases"] and submission["negative_test_cases"]
routing = (root / "skills/meter/references/api-routing.md").read_text()
missing = [name for name in effects if f"`{name}`" not in routing]
assert not missing, ("api-routing.md does not route", missing)
retired = re.compile(r"\bmeter_(?:calc_2media|collect_surfaces|mock_campaign|new_ots\w*|ots_reach\w*|ots_report|query_surfaces|statistic_profile_rate|universe)\b")
for case in submission["test_cases"] + submission["negative_test_cases"]:
    assert not retired.search(json.dumps(case)), ("retired v4 tool in review case", case["description"])
cases = openai_manifest["extensions"]["com.openai"]["review"]["test_cases"]
for key, source in (("positive", "test_cases"), ("negative", "negative_test_cases")):
    assert len(cases[key]) == len(submission[source])
    for packaged, original in zip(cases[key], submission[source]):
        assert packaged["prompt"] == original["user_prompt"]
        assert packaged["expected_behavior"] == original["expected_output"]
        assert packaged.get("tools_triggered") == original["tools_triggered"]
assert len(submission["app_info"]["subtitle"]) <= 30
for tool in submission["tools"].values():
    assert set(tool["annotations"]) == {"readOnlyHint", "openWorldHint", "destructiveHint"}
    assert all(type(v) is bool for v in tool["annotations"].values())
    assert set(tool["justifications"]) == {"read_only_justification", "open_world_justification", "destructive_justification"}
for case in submission["test_cases"]:
    assert all(name.strip() in submission["tools"] for name in case["tools_triggered"].split(","))
for case in submission["negative_test_cases"]:
    assert case["tools_triggered"] is None or all(name.strip() in submission["tools"] for name in case["tools_triggered"].split(","))
skill = (root / "skills/meter/SKILL.md").read_text()
assert skill.startswith("---\nname: meter\n")
assert "description:" in skill.split("---", 2)[1]
print("PASS: manifests, HTTPS-only MCP configuration, catalog/submission/annotation consistency, component boundaries, skill frontmatter and all Markdown references")
