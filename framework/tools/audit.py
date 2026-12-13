"""Emit a static inventory of local rule and skill discovery surfaces."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys


CLIENTS = (".claude", ".codex", ".gemini", ".agent", ".cursor")
MANAGED_PREFIXES = tuple(f"{client}/" for client in CLIENTS) + (
    ".agents/",
    ".teamai/",
    ".trellis/",
    ".opencode/",
)
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*")
VERSION = re.compile(r"[vV]?\d+[A-Za-z0-9.+_-]*")
SKILL_PATH = re.compile(r"(?<![\w./:@~-])@?((?:~/)?(?:[.\w-]+/)*SKILL\.md)(?![\w./])")
SKILL_ENTRY = re.compile(
    r"(?<![\w./:@~-])@?((?:~/)?\.(?:agents|claude|codex|gemini|agent|cursor|"
    r"teamai|trellis)/skills/[\w.-]+)(?![\w./-])"
)
LOCAL_LINK = re.compile(r"\]\((references/[\w./-]+\.md)(?:#[\w.-]+)?\)")
PROJECT_ENTRY = re.compile(
    r"(?<![\w./:@~-])@?(\.(?:trellis|teamai)/(?:workflow\.md|spec/?|tasks/?|docs/?))"
    r"(?![\w./-])"
)


def frontmatter(content):
    """Read only simple scalar name and version fields from skill frontmatter."""
    lines = content.splitlines()
    if not lines or lines[0] != "---":
        return {}
    fields = {}
    in_metadata = False
    for line in lines[1:]:
        if line == "---":
            return fields
        if line and not line.startswith((" ", "#")):
            in_metadata = line.strip() == "metadata:"
        match = re.fullmatch(r"( *)(name|version):\s+([^#]+)(?:#.*)?", line)
        if not match:
            continue
        indent, key, value = match.groups()
        value = value.strip().strip("'\x22")
        if key == "name" and not indent and IDENTIFIER.fullmatch(value):
            fields["name"] = value
        elif (
            key == "version"
            and (not indent or in_metadata)
            and VERSION.fullmatch(value)
        ):
            fields["version"] = value
    return {}


def read_document(path, allowed_names):
    try:
        source = path.resolve(strict=True)
        if source.name in allowed_names and source.is_file():
            raw = source.read_bytes()
            return raw, raw.decode("utf-8")
    except (OSError, RuntimeError, UnicodeError):
        pass
    return None


def display_path(path, root):
    if path.is_relative_to(root):
        return path.relative_to(root).as_posix()
    return "<outside-scope>"


def scan_references(path, content, root, home, scope, in_skill=False):
    references = []
    literals = set(SKILL_PATH.findall(content)) | set(SKILL_ENTRY.findall(content))
    if not in_skill:
        literals.update(PROJECT_ENTRY.findall(content))
    else:
        literals.update(LOCAL_LINK.findall(content))
    for literal in sorted(literals):
        if literal == "SKILL.md" or ".." in Path(literal).parts:
            continue
        if literal.startswith("~/"):
            target = home / literal[2:]
        elif literal.startswith("references/") and in_skill:
            target = path.parent / literal
        elif literal.startswith(("skills/", "references/")) and scope == "global":
            target = home / ".agents" / literal
        else:
            target = root / literal
        if SKILL_ENTRY.fullmatch(literal):
            target /= "SKILL.md"
        present = target.is_file() if target.suffix == ".md" else target.is_dir()
        managed = literal.lower().removeprefix("~/").startswith(MANAGED_PREFIXES)
        if in_skill and (present or not (managed or literal.startswith("references/"))):
            continue
        if (
            not in_skill
            and not present
            and not (managed or literal.startswith("skills/"))
        ):
            continue
        if target.is_relative_to(home / ".agents") and not target.is_relative_to(root):
            label = "~/" + target.relative_to(home).as_posix()
        else:
            label = display_path(target, root)
        if label != "<outside-scope>":
            references.append(
                {
                    "from": display_path(path, root),
                    "target": label,
                    "status": "present" if present else "missing",
                }
            )
    return references


def skill_paths(root, global_scope):
    locations = [(".agents/skills", "shared")]
    locations.extend((f"{client}/skills", client[1:]) for client in CLIENTS)
    if not global_scope:
        locations.extend(((".teamai/skills", "teamai"), (".trellis/skills", "trellis")))
    for relative, surface in locations:
        location = root / relative
        if location.is_dir():
            for child in sorted(location.iterdir()):
                path = child / "SKILL.md"
                if IDENTIFIER.fullmatch(child.name) and (
                    path.exists() or child.is_symlink() or path.is_symlink()
                ):
                    yield path, child.name, surface, "skill"
    for client in (".claude", ".opencode"):
        location = root / client / "commands/trellis"
        if location.is_dir():
            for path in sorted(location.glob("*.md")):
                if IDENTIFIER.fullmatch(path.stem):
                    yield path, "trellis-" + path.stem, client[1:], "command"


def relationship(paths):
    identities = {identity for _, identity, _ in paths}
    digests = {digest for _, _, digest in paths}
    if len(identities) == 1:
        return "same_source"
    if len(digests) == 1:
        return "matching_copies"
    return "different_contents"


def shared_sources(paths):
    by_identity = defaultdict(list)
    for record, identity, _ in paths:
        by_identity[identity].append(record["path"])
    return [aliases for aliases in by_identity.values() if len(aliases) > 1]


def inventory_scope(root, home, scope):
    records = []
    references = []
    missing = []
    groups = defaultdict(list)
    entries = defaultdict(set)
    kinds_by_name = defaultdict(set)
    rules = defaultdict(list)
    for path, entry, surface, kind in skill_paths(root, scope == "global"):
        relative = display_path(path, root)
        allowed_names = {"SKILL.md"} if kind == "skill" else {path.name}
        document = read_document(path, allowed_names)
        if document is None:
            missing.append(relative)
            continue
        raw, content = document
        fields = frontmatter(content)
        name = fields.get("name", entry)
        stat = path.stat()
        record = {
            "path": relative,
            "surface": surface,
            "kind": kind,
            "entry_name": entry,
            "name": name,
            "version": fields.get("version"),
        }
        is_entry_alias = path.parent.is_symlink() or path.is_symlink()
        if is_entry_alias:
            record["entry_alias"] = True
        if name != entry:
            record["name_drift"] = "alias" if is_entry_alias else "mismatch"
        if kind == "skill" and "name" not in fields:
            record["name_drift"] = "missing_declared_name"
        records.append(record)
        entries[(kind, entry)].add(name)
        kinds_by_name[name].add(kind)
        groups[(kind, name)].append(
            (record, (stat.st_dev, stat.st_ino), hashlib.sha256(raw).digest())
        )
        references.extend(
            scan_references(path, content, root, home, scope, in_skill=True)
        )

    rule_paths = (
        (
            ".agents/AGENTS.md",
            ".claude/CLAUDE.md",
            ".codex/AGENTS.md",
            ".gemini/AGENTS.md",
            ".gemini/GEMINI.md",
            ".agents/STANDARDS.md",
        )
        if scope == "global"
        else ("AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", ".trellis/workflow.md")
    )
    for relative in rule_paths:
        path = root / relative
        document = read_document(
            path, {"AGENTS.md", "CLAUDE.md", "GEMINI.md", "STANDARDS.md", "workflow.md"}
        )
        if document:
            kind = (
                "standards"
                if path.name in ("STANDARDS.md", "GEMINI.md")
                else "workflow"
                if path.name == "workflow.md"
                else "instructions"
            )
            stat = path.stat()
            rules[kind].append(
                (
                    {"path": relative},
                    (stat.st_dev, stat.st_ino),
                    hashlib.sha256(document[0]).digest(),
                )
            )
            references.extend(scan_references(path, document[1], root, home, scope))

    duplicates = []
    for (kind, name), paths in sorted(groups.items()):
        if len(paths) > 1:
            versions = sorted(
                {record["version"] for record, _, _ in paths if record["version"]}
            )
            duplicates.append(
                {
                    "kind": kind,
                    "name": name,
                    "paths": [record["path"] for record, _, _ in paths],
                    "relationship": relationship(paths),
                    "same_source_groups": shared_sources(paths),
                    "reported_versions": versions,
                    "version_drift": len(versions) > 1,
                }
            )

    result = {
        "scope": scope,
        "skill_entries": records,
        "duplicate_exposure": duplicates,
        "entry_name_conflicts": [
            {"kind": kind, "entry_name": entry, "declared_names": sorted(names)}
            for (kind, entry), names in sorted(entries.items())
            if len(names) > 1
        ],
        "cross_kind_exposure": [
            {"name": name, "kinds": sorted(kinds)}
            for name, kinds in sorted(kinds_by_name.items())
            if len(kinds) > 1
        ],
        "rule_entries": [
            {
                "kind": kind,
                "paths": [record["path"] for record, _, _ in paths],
                "relationship": relationship(paths)
                if len(paths) > 1
                else "single_entry",
                "same_source_groups": shared_sources(paths),
            }
            for kind, paths in sorted(rules.items())
        ],
        "references": sorted(
            references, key=lambda item: (item["from"], item["target"])
        ),
        "unreadable_entries": sorted(missing),
    }
    if scope != "global":
        version = read_document(root / ".trellis/.version", {".version"})
        candidate = version[1].strip() if version else ""
        result["project_entries"] = {
            "teamai": {
                "directory_present": (root / ".teamai").is_dir(),
            },
            "trellis": {
                "directory_present": (root / ".trellis").is_dir(),
                "version": candidate if VERSION.fullmatch(candidate) else None,
                "spec_path": ".trellis/spec"
                if (root / ".trellis/spec").is_dir()
                else None,
                "task_path": ".trellis/tasks"
                if (root / ".trellis/tasks").is_dir()
                else None,
            },
        }
    return result, groups


def inventory(home, projects):
    global_scope, global_groups = inventory_scope(home, home, "global")
    scopes = [global_scope]
    for project in sorted(set(projects)):
        scope, groups = inventory_scope(project, home, "project:" + project.name)
        overlap = []
        for kind, name in sorted(groups.keys() & global_groups.keys()):
            local_items = groups[(kind, name)]
            global_items = global_groups[(kind, name)]
            overlap.append(
                {
                    "kind": kind,
                    "name": name,
                    "relationship": relationship(local_items + global_items),
                    "project_paths": [record["path"] for record, _, _ in local_items],
                    "global_paths": [record["path"] for record, _, _ in global_items],
                }
            )
        scope["overlap_with_global"] = overlap
        scopes.append(scope)
    return {
        "schema_version": 1,
        "runtime_use": "unobserved",
        "comparison_scope": "entry document only",
        "scopes": scopes,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inventory", action="store_true", help="emit static discovery as JSON"
    )
    parser.add_argument(
        "--home", type=Path, default=Path.home(), help="home directory to inventory"
    )
    parser.add_argument(
        "--project", type=Path, action="append", default=[], help="add a project root"
    )
    options = parser.parse_args(argv)
    home = options.home.expanduser().resolve()
    projects = [path.expanduser().resolve() for path in options.project]
    if not home.is_dir() or not all(path.is_dir() for path in projects):
        parser.error("--home and each --project must name an existing directory")
    print(json.dumps(inventory(home, projects), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
