#!/usr/bin/env bash
# Validate the marketplace and every plugin in it.
#
# 1. `claude plugin validate .` on the marketplace manifest.
# 2. `claude plugin validate plugins/<name>` for each plugin directory.
# 3. Structural checks the CLI does not cover: JSON syntax, `source` paths
#    that exist, marketplace/plugin.json name agreement, license fields,
#    skill names, and plugin directories missing from marketplace.json.
# 4. Shared skills: every shared/skills/<skill>/ must exist, byte for byte,
#    in plugins/code/skills/ and plugins/work/skills/ (scripts/sync-shared.sh).
# 5. OpenAI configs (ChatGPT and Codex): .agents/plugins/marketplace.json and
#    plugins/<name>/plugin.json must match what scripts/build-openai.py
#    generates, and each plugin.json must fit the portable Agent Plugins
#    schema's top-level rules.
# 6. Skill script tests: every skill scripts/ directory with Python scripts
#    must include test_*.py tests, and all discovered tests must pass.
# 7. Plugin version bumps (when --base <git-ref> is passed, as in PR CI):
#    any existing plugin whose shipped files changed since <git-ref> must
#    bump its semver version in plugins/<name>/.claude-plugin/plugin.json.
#
# Exits non-zero if any step fails. If the `claude` CLI is not installed,
# steps 1 and 2 are skipped with a warning and steps 3-6 still run.
#
# Usage: scripts/validate.sh [--base <git-ref>]   (from anywhere inside the repo)

set -uo pipefail

BASE_REF=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --base)
      if [ "$#" -lt 2 ]; then
        echo "FAIL: --base requires a git ref" >&2
        exit 1
      fi
      BASE_REF="$2"
      shift 2
      ;;
    *)
      echo "FAIL: unknown argument: $1 (usage: scripts/validate.sh [--base <git-ref>])" >&2
      exit 1
      ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

failed=0
fail() { echo "FAIL: $*" >&2; failed=1; }

if ! command -v python3 >/dev/null 2>&1; then
  echo "FAIL: python3 is required for the structural checks" >&2
  exit 1
fi

# --- 1 & 2: claude plugin validate -----------------------------------------
if command -v claude >/dev/null 2>&1; then
  echo "==> claude plugin validate . (marketplace)"
  claude plugin validate . || fail "marketplace manifest failed validation"

  for dir in plugins/*/; do
    [ -d "$dir" ] || continue
    dir="${dir%/}"
    echo
    echo "==> claude plugin validate $dir"
    claude plugin validate "$dir" || fail "$dir failed validation"
  done
else
  echo "WARN: claude CLI not found; skipping 'claude plugin validate'." >&2
  echo "      Install it with: npm i -g @anthropic-ai/claude-code" >&2
fi

# --- 3: structural checks ---------------------------------------------------
echo
echo "==> structural checks"
python3 -B -I - "$ROOT" <<'PY' || failed=1
import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
errors = []

# Reserved marketplace names. `claude plugin validate` accepts these, but
# `claude plugin marketplace add` refuses them. Source:
# https://code.claude.com/docs/en/plugins/marketplace-reference.md#reserved-names
RESERVED = {
    "claude-code-marketplace", "claude-code-plugins", "claude-plugins-official",
    "anthropic-marketplace", "anthropic-plugins", "agent-skills",
    "anthropic-agent-skills", "life-sciences", "knowledge-work-plugins",
    "claude-for-legal", "claude-for-financial-services",
    "financial-services-plugins", "first-party-plugins", "claude-tag-plugins",
    "claude-community", "claude-plugins-community", "healthcare",
    "anthropic-plugin-directory", "claude-plugin-directory",
    "inline", "builtin", "skills-dir", "synced", "claude-plugin-test",
    "npm", "pip", "uv", "cargo", "github", "gh",
}
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_NAME = KEBAB  # Agent Skills spec: lowercase, digits, single hyphens
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"{path.relative_to(root)}: file not found")
    except json.JSONDecodeError as e:
        errors.append(f"{path.relative_to(root)}: invalid JSON: {e}")
    return None


def frontmatter_fields(md_path):
    text = md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return {}
    fields = {}
    for line in m.group(1).splitlines():
        if not line or line[0].isspace():
            continue
        k, sep, v = line.partition(":")
        if sep:
            fields[k.strip()] = v.strip().strip("'\"")
    return fields


market = load_json(root / ".claude-plugin" / "marketplace.json")
if market is not None:
    mname = market.get("name", "")
    if not KEBAB.match(mname):
        errors.append(f"marketplace name {mname!r} is not kebab-case")
    if mname.lower() in RESERVED or mname.startswith("claudeai-"):
        errors.append(f"marketplace name {mname!r} is reserved by Claude Code")

    owner = market.get("owner") or {}
    owner_name = owner.get("name") if isinstance(owner, dict) else None
    owner_url = owner.get("url") if isinstance(owner, dict) else None
    if not isinstance(owner_name, str) or not owner_name:
        errors.append(".claude-plugin/marketplace.json: missing 'owner.name'")
    if not isinstance(owner_url, str) or not owner_url.startswith("https://"):
        errors.append(
            ".claude-plugin/marketplace.json: 'owner.url' must be an https:// URL"
        )

    listed_dirs = set()
    seen_names = set()
    for i, entry in enumerate(market.get("plugins", [])):
        name = entry.get("name")
        source = entry.get("source")
        where = f"plugins[{i}] ({name or '?'})"

        if not name:
            errors.append(f"{where}: missing 'name'")
            continue
        if name in seen_names:
            errors.append(f"{where}: duplicate plugin name")
        seen_names.add(name)
        if not entry.get("description"):
            errors.append(f"{where}: missing 'description'")

        if not isinstance(source, str):
            # Remote sources (github, url, ...) are allowed but not checked here.
            continue
        if not source.startswith("./"):
            errors.append(f"{where}: source {source!r} must start with './'")
        if ".." in Path(source).parts:
            errors.append(f"{where}: source {source!r} must not contain '..'")
            continue

        pdir = (root / source).resolve()
        listed_dirs.add(pdir)
        if not pdir.is_dir():
            errors.append(f"{where}: source directory {source} does not exist")
            continue
        if pdir.name != name:
            errors.append(
                f"{where}: directory name {pdir.name!r} must match plugin name "
                f"{name!r} (tag-releases.yml reads git log for plugins/{name})"
            )

        manifest = pdir / ".claude-plugin" / "plugin.json"
        plugin = load_json(manifest)
        if plugin is None:
            continue
        rel = manifest.relative_to(root)
        if plugin.get("name") != name:
            errors.append(
                f"{where}: name does not match {rel} name "
                f"{plugin.get('name')!r} (install fails with "
                "'Plugin not found in marketplace')"
            )
        if not plugin.get("license"):
            errors.append(f"{rel}: missing 'license'")
        version = plugin.get("version")
        if not isinstance(version, str) or not version:
            errors.append(f"{rel}: missing 'version'")
        elif not SEMVER.match(version):
            errors.append(
                f"{rel}: version {version!r} must be semver (MAJOR.MINOR.PATCH)"
            )
        if not isinstance(plugin.get("description"), str) or not plugin["description"].strip():
            errors.append(f"{rel}: missing 'description'")

        author = plugin.get("author")
        if not isinstance(author, dict):
            errors.append(
                f"{rel}: missing 'author' object matching marketplace owner"
            )
        else:
            if not isinstance(author.get("name"), str) or not author["name"]:
                errors.append(f"{rel}: missing 'author.name'")
            elif owner_name and author["name"] != owner_name:
                errors.append(
                    f"{rel}: author.name {author['name']!r} must match "
                    f"marketplace owner.name {owner_name!r}"
                )
            if not isinstance(author.get("url"), str) or not author["url"].startswith("https://"):
                errors.append(f"{rel}: 'author.url' must be an https:// URL")
            elif owner_url and author["url"] != owner_url:
                errors.append(
                    f"{rel}: author.url {author['url']!r} must match "
                    f"marketplace owner.url {owner_url!r}"
                )
        for url_field in ("homepage", "repository"):
            val = plugin.get(url_field)
            if not isinstance(val, str) or not val.startswith("https://"):
                errors.append(f"{rel}: {url_field!r} must be an https:// URL")

        if "version" in entry:
            errors.append(
                f"{where}: set 'version' only in {rel}, not in the "
                "marketplace entry (plugin.json wins silently)"
            )

        skills_dir = pdir / "skills"
        if skills_dir.is_dir():
            for sdir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
                srel = sdir.relative_to(root)
                skill_md = sdir / "SKILL.md"
                if not skill_md.is_file():
                    errors.append(f"{srel}: missing SKILL.md")
                    continue
                fm = frontmatter_fields(skill_md)
                sname = fm.get("name")
                if not sname:
                    errors.append(f"{srel}/SKILL.md: missing 'name' in frontmatter")
                else:
                    if not SKILL_NAME.match(sname) or len(sname) > 64:
                        errors.append(
                            f"{srel}/SKILL.md: name {sname!r} must be lowercase "
                            "letters, digits, and single hyphens, max 64 chars"
                        )
                    if sname != sdir.name:
                        errors.append(
                            f"{srel}/SKILL.md: name {sname!r} does not match "
                            f"folder name {sdir.name!r}"
                        )
                sdesc = fm.get("description", "")
                if not sdesc:
                    errors.append(
                        f"{srel}/SKILL.md: missing 'description' in frontmatter"
                    )
                elif len(sdesc) > 1024:
                    errors.append(
                        f"{srel}/SKILL.md: frontmatter 'description' is "
                        f"{len(sdesc)} chars (Agent Skills spec max is 1024)"
                    )

        agents_dir = pdir / "agents"
        if agents_dir.is_dir():
            for agent_md in sorted(agents_dir.glob("*.md")):
                arel = agent_md.relative_to(root)
                afm = frontmatter_fields(agent_md)
                aname = afm.get("name")
                if not aname:
                    errors.append(f"{arel}: missing 'name' in frontmatter")
                else:
                    if not KEBAB.match(aname):
                        errors.append(f"{arel}: name {aname!r} must be kebab-case")
                    if aname != agent_md.stem:
                        errors.append(
                            f"{arel}: name {aname!r} does not match filename "
                            f"{agent_md.stem!r}"
                        )
                if not afm.get("description"):
                    errors.append(f"{arel}: missing 'description' in frontmatter")

    plugins_root = root / "plugins"
    if plugins_root.is_dir():
        for d in sorted(p for p in plugins_root.iterdir() if p.is_dir()):
            if d.resolve() not in listed_dirs:
                errors.append(
                    f"{d.relative_to(root)}: directory has no entry in marketplace.json"
                )

# Shared skill references are copied per skill so each skill stays
# standalone. Every copy of the same file name must match.
SHARED_REFS = ("BACKENDS.md", "LEDGER.md", "SOURCES.md")
for ref in SHARED_REFS:
    copies = sorted((root / "plugins").glob(f"*/skills/*/references/{ref}"))
    texts = {c: c.read_bytes() for c in copies}
    if len(set(texts.values())) > 1:
        first = copies[0]
        for c in copies[1:]:
            if texts[c] != texts[first]:
                errors.append(
                    f"{c.relative_to(root)} differs from {first.relative_to(root)}; "
                    f"copies of {ref} must be identical"
                )


def strip_fenced_code(text):
    out, in_fence = [], False
    for line in text.splitlines():
        if re.match(r"^\s*```", line):
            in_fence = not in_fence
            out.append("")
        else:
            out.append("" if in_fence else line)
    return "\n".join(out)


def heading_slugs(text):
    slugs = set()
    for heading in re.findall(r"^#{1,6}\s+(.+)$", strip_fenced_code(text), re.M):
        s = re.sub(r"[^\w\s-]", "", heading.strip().lower())
        slugs.add(re.sub(r"\s+", "-", s))
    return slugs


readme_path = root / "README.md"
readme_text = readme_path.read_text(encoding="utf-8") if readme_path.is_file() else ""
shared_root = root / "shared" / "skills"
shared_skills = (
    sorted(p.name for p in shared_root.iterdir() if p.is_dir())
    if shared_root.is_dir()
    else []
)
shared_set = set(shared_skills)

if market is not None:
    for entry in market.get("plugins", []):
        name = entry.get("name")
        source = entry.get("source")
        if not name or not isinstance(source, str):
            continue
        pdir = (root / source).resolve()
        if not pdir.is_dir():
            continue

        if f"(plugins/{name})" not in readme_text:
            errors.append(
                f"README.md: missing Plugins table entry linking to plugins/{name}"
            )

        skills_dir = pdir / "skills"
        plugin_skills = (
            sorted(p.name for p in skills_dir.iterdir() if p.is_dir())
            if skills_dir.is_dir()
            else []
        )

        plugin_readme = pdir / "README.md"
        if not plugin_readme.is_file():
            errors.append(f"plugins/{name}/README.md: file not found")
        else:
            pr_text = plugin_readme.read_text(encoding="utf-8")
            for sk in plugin_skills:
                if f"`{sk}`" not in pr_text:
                    errors.append(
                        f"plugins/{name}/README.md: does not list skill `{sk}`"
                    )

        for sk in plugin_skills:
            if sk in shared_set and name in ("code", "work"):
                continue
            cmd = f"`/{name}:{sk}`"
            if cmd not in readme_text:
                errors.append(
                    f"README.md: missing slash command {cmd} in Plugins table"
                )

        if shared_skills and name in ("code", "work"):
            mdesc = entry.get("description", "")
            for sk in shared_skills:
                if not re.search(rf"\b{re.escape(sk)}\b", mdesc):
                    errors.append(
                        f".claude-plugin/marketplace.json ({name}): description does "
                        f"not mention shared skill {sk!r} (update description and run "
                        "scripts/build-openai.py)"
                    )
            manifest = pdir / ".claude-plugin" / "plugin.json"
            if manifest.is_file():
                pdesc = load_json(manifest)
                if pdesc is not None:
                    for sk in shared_skills:
                        if not re.search(rf"\b{re.escape(sk)}\b", pdesc.get("description", "")):
                            errors.append(
                                f"{manifest.relative_to(root)}: description does not "
                                f"mention shared skill {sk!r} (update description and "
                                "run scripts/build-openai.py)"
                            )

if shared_skills:
    for doc_rel in ("README.md", "CONTRIBUTING.md", "shared/README.md"):
        doc = root / doc_rel
        if not doc.is_file():
            continue
        dtext = doc.read_text(encoding="utf-8")
        for sk in shared_skills:
            if f"`{sk}`" not in dtext:
                errors.append(f"{doc_rel}: missing shared skill `{sk}`")

link_re = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
slug_cache = {}
for md in sorted(root.rglob("*.md")):
    if ".git" in md.parts:
        continue
    cleaned = strip_fenced_code(md.read_text(encoding="utf-8"))
    for lineno, line in enumerate(cleaned.splitlines(), 1):
        for m in link_re.finditer(line):
            raw = m.group(1).strip()
            if not raw or raw.startswith(("http://", "https://", "mailto:")):
                continue
            path_part, _, anchor = raw.partition("#")
            target = (md.parent / path_part).resolve() if path_part else md.resolve()
            if not target.exists():
                errors.append(
                    f"{md.relative_to(root)}:{lineno}: broken relative link {raw!r}"
                )
            elif anchor and target.is_file() and target.suffix == ".md":
                if target not in slug_cache:
                    slug_cache[target] = heading_slugs(target.read_text(encoding="utf-8"))
                if anchor not in slug_cache[target]:
                    errors.append(
                        f"{md.relative_to(root)}:{lineno}: broken heading anchor {raw!r}"
                    )

if (root / ".git").exists():
    tracked_pyc = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--", "*__pycache__*", "*.pyc"],
        capture_output=True,
        text=True,
    )
    if tracked_pyc.returncode == 0 and tracked_pyc.stdout.strip():
        files = ", ".join(tracked_pyc.stdout.strip().splitlines())
        errors.append(
            f"tracked Python bytecode found ({files}); remove with git rm --cached"
        )

for e in errors:
    print(f"FAIL: {e}", file=sys.stderr)
if errors:
    sys.exit(1)
print("structural checks passed")
PY

# --- 4: shared skills match their source -------------------------------------
echo
echo "==> shared skills"
shared_failed=0
for src in shared/skills/*/; do
  [ -d "$src" ] || continue
  skill="$(basename "$src")"
  for domain in code work; do
    dest="plugins/$domain/skills/$skill"
    if [ ! -d "$dest" ]; then
      fail "$dest missing; run scripts/sync-shared.sh"
      shared_failed=1
    elif ! diff -r --exclude=__pycache__ --exclude='*.pyc' "${src%/}" "$dest" >/dev/null; then
      fail "$dest differs from shared/skills/$skill; edit shared/skills/ and run scripts/sync-shared.sh"
      shared_failed=1
    fi
  done
done
[ "$shared_failed" -eq 0 ] && echo "shared skills match"

# --- 5: OpenAI configs (ChatGPT and Codex) -----------------------------------
echo
echo "==> OpenAI configs"
python3 -B -I scripts/build-openai.py --check || failed=1
python3 -B -I - "$ROOT" <<'PY' || failed=1
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
errors = []
# Top-level rules from https://agent-plugins.org/schemas/1.0.0/plugin.schema.json
# (additionalProperties: false; $schema and name required).
ALLOWED = {"$schema", "name", "version", "description", "author", "homepage",
           "repository", "license", "keywords", "extensions"}
NAME = re.compile(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")

market = json.loads((root / ".agents/plugins/marketplace.json").read_text())
for entry in market.get("plugins", []):
    where = f".agents/plugins/marketplace.json ({entry.get('name', '?')})"
    for key in ("name", "source", "policy", "category"):
        if key not in entry:
            errors.append(f"{where}: missing {key!r}")
    path = entry.get("source", {}).get("path", "")
    pdir = root / path
    manifest = pdir / "plugin.json"
    if not manifest.is_file():
        errors.append(f"{where}: {path}/plugin.json not found")
        continue
    data = json.loads(manifest.read_text())
    rel = manifest.relative_to(root)
    extra = set(data) - ALLOWED
    if extra:
        errors.append(f"{rel}: keys not allowed by the schema: {sorted(extra)}")
    for key in ("$schema", "name"):
        if key not in data:
            errors.append(f"{rel}: missing {key!r}")
    if not NAME.match(data.get("name", "")) or len(data.get("name", "")) > 64:
        errors.append(f"{rel}: name {data.get('name')!r} fails the schema pattern")
    openai = data.get("extensions", {}).get("com.openai", {})
    skill = openai.get("onboardingSkill")
    if skill and (not skill.startswith("./") or not (pdir / skill).is_file()):
        errors.append(f"{rel}: onboardingSkill {skill!r} must be a ./ path that exists")
    if not (pdir / "skills").is_dir():
        errors.append(f"{rel}: no skills/ directory for ChatGPT and Codex to load")

for e in errors:
    print(f"FAIL: {e}", file=sys.stderr)
if errors:
    sys.exit(1)
print("OpenAI manifests pass schema checks")
PY

# --- 6: skill script tests ---------------------------------------------------
echo
echo "==> skill script tests"
python3 -B -I - "$ROOT" <<'PY' || failed=1
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
shared_root = root / "shared" / "skills"
shared_skills = (
    {p.name for p in shared_root.iterdir() if p.is_dir()}
    if shared_root.is_dir()
    else set()
)

script_dirs = []
if shared_root.is_dir():
    script_dirs.extend(sorted(shared_root.glob("*/scripts")))
for sdir in sorted((root / "plugins").glob("*/skills/*/scripts")):
    if sdir.parent.name in shared_skills:
        continue
    script_dirs.append(sdir)

errors = []
ran = 0
for sdir in script_dirs:
    if not sdir.is_dir():
        continue
    py_files = sorted(sdir.glob("*.py"))
    tests = [p for p in py_files if p.name.startswith("test_")]
    impls = [p for p in py_files if not p.name.startswith("test_")]
    rel_dir = sdir.relative_to(root)
    if impls and not tests:
        errors.append(
            f"{rel_dir}: has Python script(s) ({', '.join(p.name for p in impls)}) "
            "but no test_*.py; add unit tests alongside the scripts"
        )
        continue
    for test in tests:
        ran += 1
        rel = test.relative_to(root)
        proc = subprocess.run(
            [sys.executable, "-B", "-I", str(test)],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            summary = (proc.stderr or proc.stdout).strip().splitlines()[-1]
            print(f"{rel}: {summary}")
        else:
            sys.stderr.write(proc.stdout)
            sys.stderr.write(proc.stderr)
            errors.append(f"{rel} failed")

for e in errors:
    print(f"FAIL: {e}", file=sys.stderr)
if errors:
    sys.exit(1)
if ran == 0:
    print("no skill script tests found")
PY

# --- 7: plugin version bumps (when --base <git-ref> is given) ----------------
if [ -n "$BASE_REF" ]; then
  echo
  echo "==> plugin version bumps (vs $BASE_REF)"
  python3 -B -I - "$ROOT" "$BASE_REF" <<'PY' || failed=1
import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
base_ref = sys.argv[2]
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$")


def parse_semver(v):
    m = SEMVER_RE.match(str(v))
    if not m:
        return None
    major, minor, patch, pre = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
    return (major, minor, patch, 0 if pre else 1, pre or "")


def is_shipped_plugin_file(rel_path):
    parts = Path(rel_path).parts
    if len(parts) < 3 or parts[0] != "plugins":
        return False
    sub = parts[2:]
    if sub == ("README.md",):
        return False
    if len(sub) == 3 and sub[0] == "skills" and sub[2] == "README.md":
        return False
    if len(sub) == 4 and sub[0] == "skills" and sub[2] == "scripts" and sub[3].startswith("test_"):
        return False
    return True


diff = subprocess.run(
    ["git", "-C", str(root), "diff", "--name-only", base_ref],
    capture_output=True,
    text=True,
)
if diff.returncode != 0:
    print(f"FAIL: could not diff against --base {base_ref!r}: {diff.stderr.strip()}", file=sys.stderr)
    sys.exit(1)

changed_plugins = {}
for rel in diff.stdout.splitlines():
    if is_shipped_plugin_file(rel):
        plugin = Path(rel).parts[1]
        changed_plugins.setdefault(plugin, []).append(rel)

errors = []
for name in sorted(changed_plugins):
    manifest = root / "plugins" / name / ".claude-plugin" / "plugin.json"
    if not manifest.is_file():
        continue
    old_show = subprocess.run(
        ["git", "-C", str(root), "show", f"{base_ref}:plugins/{name}/.claude-plugin/plugin.json"],
        capture_output=True,
        text=True,
    )
    if old_show.returncode != 0:
        continue
    try:
        old_ver = json.loads(old_show.stdout).get("version")
        new_ver = json.loads(manifest.read_text(encoding="utf-8")).get("version")
    except json.JSONDecodeError as e:
        errors.append(f"plugins/{name}: could not parse plugin.json for version check: {e}")
        continue

    old_parsed, new_parsed = parse_semver(old_ver), parse_semver(new_ver)
    if old_parsed is None or new_parsed is None:
        errors.append(
            f"plugins/{name}: non-semver version (base={old_ver!r}, current={new_ver!r})"
        )
        continue
    if new_parsed <= old_parsed:
        errors.append(
            f"plugins/{name}: shipped files changed since {base_ref} without bumping "
            f"version in plugins/{name}/.claude-plugin/plugin.json (base: {old_ver}, "
            f"current: {new_ver}; bump version and run scripts/build-openai.py)"
        )

for e in errors:
    print(f"FAIL: {e}", file=sys.stderr)
if errors:
    sys.exit(1)
print("plugin version bumps ok")
PY
fi

echo
if [ "$failed" -ne 0 ]; then
  echo "Validation FAILED" >&2
  exit 1
fi
echo "Validation passed"
