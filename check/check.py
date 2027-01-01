#!/usr/bin/env python3
"""The Swad-Sangam code check. Run by .github/workflows/check.yml.

  check.py look     what kind of project is this?
  check.py safety   passwords, open databases and broken files
  check.py node     install, type check, test and build each Node part
  check.py php      look for PHP errors in a Laravel backend
  check.py flutter  put the errors from analyze.txt on the right lines
  check.py tests    read the app's test results from tests.txt
  check.py result   one table in plain words, and the final yes or no

Only what is NEW in a change can stop it. Old problems never block new work.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

OK, WARN, STOP = "✅", "⚠️", "❌"
NOTES = os.path.join(os.environ.get("RUNNER_TEMP", tempfile.gettempdir()), "check-notes.jsonl")
EMPTY = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git's name for "no files at all"
MAIN = os.environ.get("MAIN_BRANCH", "main")
EVENT = os.environ.get("GITHUB_EVENT_NAME", "")


def run(*cmd, **more):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", **more)


def git(*args):
    r = run("git", "-c", "core.quotepath=off", *args)
    return r.stdout if r.returncode == 0 else ""


def note(icon, what, detail):
    """One line in the final table"""
    with open(NOTES, "a", encoding="utf-8") as f:
        f.write(json.dumps([icon, what, detail], ensure_ascii=False) + "\n")
    print(f"{icon} {what}: {detail}")


def mark(level, path, line, text):
    """A mark on the exact line in the pull request's Files tab"""
    def clean(s):
        return str(s).replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    where = clean(path).replace(",", "%2C").replace(":", "%3A")
    print(f"::{level} file={where},line={line or 1}::{clean(text)}")


def names(paths, most=4):
    paths = sorted(set(paths))
    return ", ".join(paths[:most]) + (f" and {len(paths) - most} more" if len(paths) > most else "")


# ------------------------------------------------------- what kind of project

NOT_OURS = re.compile(r"(^|/)(node_modules|vendor|third_party|Pods|build|dist)/|\.min\.js$")


def rule_runs_it():
    """Older projects still start this check themselves as well. Once the organisation's
    rule runs it on every pull request, that second copy has nothing to do."""
    ours = os.environ.get("GITHUB_WORKFLOW_REF", "").startswith("Swad-Sangam/.github/")
    if EVENT != "pull_request" or ours:
        return False
    try:
        ask = urllib.request.Request(
            f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}"
            f"/rules/branches/{urllib.parse.quote(os.environ['GITHUB_BASE_REF'], safe='')}",
            headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}"})
        return any(rule["type"] == "workflows" for rule in json.load(urllib.request.urlopen(ask, timeout=20)))
    except (KeyError, OSError, ValueError):
        return False


def look():
    if rule_runs_it():
        print("skip=true")
        return
    files = git("ls-files", "-z").split("\0")
    top = {f for f in files if "/" not in f}
    flutter = "pubspec.yaml" in top
    laravel = {"artisan", "composer.json"} <= top
    web = "firebase.json" in top and '"hosting"' in open("firebase.json", encoding="utf-8").read()
    # widget_test.dart comes with every new Flutter app and says nothing about ours
    app_tests = [f for f in files if re.match(r"test/.*_test\.dart$", f) and f != "test/widget_test.dart"]
    node = [os.path.dirname(f) or "." for f in files
            if re.fullmatch(r"([^/]+/){0,2}package\.json", f) and not NOT_OURS.search(f)]
    if flutter or laravel:
        node = [n for n in node if n != "."]
    for name, value in {
        "flutter": flutter, "flutter-tests": bool(app_tests), "flutter-web": web,
        "laravel": laravel, "node": " ".join(sorted(node)),
    }.items():
        print(f"{name}={str(value).lower() if isinstance(value, bool) else value}")


# --------------------------------------------------------------------- safety

def new_range():
    """(commits to read, older version to compare with, newest version)"""
    def real(c):
        return bool(c.strip("0")) and git("cat-file", "-t", c).strip() == "commit"
    head = git("rev-parse", os.environ.get("HEAD_SHA") or "HEAD").strip()
    base = os.environ.get("BASE_SHA", "")
    if not real(base):
        # a new branch is compared with main, a run by hand on main with the change before
        base = git("merge-base", f"origin/{MAIN}", head).strip()
        if base == head:
            base = git("rev-parse", "--verify", "-q", f"{head}^").strip() if EVENT != "push" else ""
    older = git("merge-base", base, head).strip() if base else ""
    if not older:  # the very first push of a project: read everything
        return head, EMPTY, head
    return f"{base}..{head}", older, head


def changed(older, head, kinds="AMR"):
    return [f for f in git("diff", "--name-only", "-z", f"--diff-filter={kinds}", older, head).split("\0") if f]


def new_lines(older, head, *paths):
    """(file, line number, text) of every added line"""
    path, n = "", 0
    for row in git("diff", "-U0", "--no-color", "--no-ext-diff", older, head, "--", *paths).split("\n"):
        if row.startswith("+++ "):
            path = row[6:].rstrip("\t") if row.startswith("+++ b/") else ""
        elif row.startswith("@@"):
            n = int(re.search(r"\+(\d+)", row).group(1))
        elif row.startswith("+") and path:
            yield path, n, row[1:]
            n += 1


TESTS = re.compile(r"(^|/)(tests?|__tests__|test_tools)/|[._-]test\.\w+$")
# A Firebase web key is public on purpose: the database rules protect the data
FIREBASE = re.compile(r"authDomain|messagingSenderId|firebaseapp\.com|mobilesdk_app_id|"
                      r"FirebaseOptions|identitytoolkit|GOOGLE_APP_ID")


def passwords(commits, older, head):
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "found.json")
        r = run(os.environ.get("GITLEAKS", "gitleaks"), "git", ".", f"--log-opts={commits}", "--no-banner",
                "--log-level=error", "--exit-code=0", "--report-format=json", f"--report-path={out}")
        if r.returncode or not os.path.exists(out):
            sys.exit(f"The password scan could not run: {r.stderr.strip()[-500:]}")
        found = json.load(open(out, encoding="utf-8")) or []
    bad, gone = {}, set()
    for x in found:  # x["Secret"] is the real value: never print it
        path, rule = x["File"], x["RuleID"]
        if rule == "gcp-api-key" and FIREBASE.search(git("show", f"{x['Commit']}:{path}")):
            continue
        if rule == "generic-api-key" and (TESTS.search(path) or NOT_OURS.search(path)):
            continue
        if x["Secret"] in git("show", f"{head}:{path}"):
            bad.setdefault((path, x["StartLine"]), (rule, x["Commit"]))
        else:
            gone.add(path)
    for path in changed(older, head, "A"):
        file = path.rsplit("/", 1)[-1]
        if re.search(r"\.(jks|keystore|p12|pfx)$", file) or file == "key.properties":
            bad[path, 1] = ("app signing key", head)
        elif re.fullmatch(r"\.env(\..+)?", file) and not re.search(r"example|sample|template", file):
            for i, row in enumerate(git("show", f"{head}:{path}").split("\n"), 1):
                if re.match(r"\s*\w*(SECRET|PASSWORD|TOKEN|PRIVATE|_KEY)\w*\s*=\s*[\"']?[^\s\"'#]{6,}", row):
                    bad.setdefault((path, i), ("password in a .env file", head))
    for (path, line), (rule, commit) in sorted(bad.items()):
        mark("error", path, line,
             f"A password or key is saved in the code ({rule}, commit {commit[:7]}). 1) Change that key now, "
             "because it stays in the history. 2) Take it out of the code and keep the new one in the server "
             "settings or GitHub Secrets. Not a real password? Put gitleaks:allow in a comment on that line.")
    if bad:
        note(STOP, "Passwords and keys", f"{len(bad)} found in {names(p for p, _ in bad)}")
    elif gone:
        note(WARN, "Passwords and keys", f"removed again from {names(gone)}, but still in the history. Change that key")
    else:
        note(OK, "Passwords and keys", "none in the new code")


def open_database(older, head):
    """Firebase rules that let people in without logging in"""
    stop = warn = 0
    for path, n, row in new_lines(older, head, "*.rules", "*.rules.json"):
        row = row.split("//")[0]
        m = re.search(r"\ballow\s+([\w,\s]+?)\s*(?::\s*if\s+true\s*)?;", row) \
            or re.search(r'"\.(read|write)"\s*:\s*"?true\b', row)
        can = set(re.findall(r"\w+", m.group(1))) if m else set()
        if "write" in can or re.search(r"request\.time\s*<\s*timestamp", row):
            stop += 1
            mark("error", path, n, "Anyone on the internet can change or delete this data without logging in. "
                                   "Ask for a login (request.auth != null) and check who it is.")
        elif can:
            warn += 1
            mark("warning", path, n, f"Anyone can {', '.join(sorted(can))} this without logging in. "
                                     "Only right for information that is public.")
    if stop:
        note(STOP, "Database lock", f"{stop} new rule(s) let anyone change the data without logging in")
    elif warn:
        note(WARN, "Database lock", f"{warn} new rule(s) let people in without logging in. Make sure that is on purpose")
    else:
        note(OK, "Database lock", "nothing new is open to everyone")


def js_error(path):
    r = run("node", "--check", path)
    if r.returncode:
        with tempfile.TemporaryDirectory() as tmp:  # browser modules are fine too
            module = shutil.copy(path, os.path.join(tmp, "module.mjs"))
            if run("node", "--check", module).returncode == 0:
                return None
        line, error = re.search(r":(\d+)\n", r.stderr), re.search(r"^\w*Error:.*$", r.stderr, re.M)
        return line and line.group(1), error.group(0) if error else "JavaScript error"
    return None


def json_error(path):
    try:
        json.loads(open(path, encoding="utf-8-sig").read() or "null")
    except ValueError as e:
        return getattr(e, "lineno", 1), f"JSON error: {e}"
    return None


def broken_files(older, head):
    """Files a computer can't read, and half finished merges"""
    bad = []
    for path in changed(older, head):
        if NOT_OURS.search(path) or not os.path.isfile(path):
            continue
        error = None
        if re.search(r"\.[mc]?js$", path):
            error = js_error(path)
        elif path.endswith(".json") and not re.search(r"(^|/)(\.vscode/|[tj]sconfig|devcontainer)", path):
            error = json_error(path)
        if error:
            bad.append(path)
            mark("error", path, *error)
    for path, n, row in new_lines(older, head):
        if re.match(r"(<{7}|>{7}) \S", row) and not path.endswith(".md"):
            bad.append(path)
            mark("error", path, n, "Half finished merge: two versions of the code are both still here. Keep the right one.")
    if bad:
        note(STOP, "Broken files", names(bad))
    else:
        note(OK, "Broken files", "none")


def safety():
    commits, older, head = new_range()
    print(f"Reading {git('rev-list', '--count', commits).strip()} new commit(s) "
          f"and {len(changed(older, head))} changed file(s)\n")
    passwords(commits, older, head)
    open_database(older, head)
    broken_files(older, head)
    if any(f.startswith(".github/") for f in changed(older, head, "AMRD")):
        note(WARN, "The check itself", "this change edits the .github folder. Look at it before approving")


# ------------------------------------------------- the parts of each project

def node():
    for folder in os.environ["NODE_DIRS"].split():
        scripts = json.load(open(os.path.join(folder, "package.json"), encoding="utf-8")).get("scripts") or {}
        locked = os.path.exists(os.path.join(folder, "package-lock.json"))
        steps = {"install": ["npm", "ci" if locked else "install", "--no-audit", "--no-fund"]}
        for step, script in (("type check", "typecheck"), ("tests", "test"),
                             ("database lock tests", "test:rules"), ("build", "build")):
            if script in scripts and "no test specified" not in scripts[script]:
                steps[step] = ["npm", "run", script]
        env = dict(os.environ)
        if any("emulator" in scripts.get(s, "") for s in ("test", "test:rules")):
            # these tests start a practice copy of Firebase, which needs Java 21 and Firebase's own tool
            env["PATH"] = os.path.join(env.get("JAVA_HOME_21_X64", ""), "bin") + os.pathsep + env["PATH"]
            if not shutil.which("firebase"):
                subprocess.run(["npm", "install", "--global", "--no-audit", "--no-fund", "firebase-tools@15"])
        what = "Website code" if folder == "." else f"Server code ({folder})"
        for step, cmd in steps.items():
            print(f"::group::{folder}: {' '.join(cmd)}", flush=True)
            try:
                code = subprocess.run(cmd, cwd=folder, env=env, timeout=900).returncode
            except subprocess.TimeoutExpired:
                code = 1
            print("::endgroup::", flush=True)
            if code:
                mark("error", os.path.join(folder, "package.json"), 1,
                     f"'{' '.join(cmd)}' failed in {folder}. The log of this step says why.")
                note(STOP, what, f"{step} failed")
                break
        else:
            note(OK, what, ", ".join(steps) + " OK")


def php():
    bad = []
    for path in git("ls-files", "app", "bootstrap", "config", "database", "routes", "tests").split("\n"):
        if path.endswith(".php"):
            r = run("php", "-l", path)
            if r.returncode:
                text = r.stdout + r.stderr
                line = re.search(r"on line (\d+)", text)
                bad.append(path)
                mark("error", path, line and line.group(1), next((t for t in text.split("\n") if "rror" in t), "PHP error"))
    if bad:
        note(STOP, "Server code", f"PHP errors, the server would crash: {names(bad)}")
    else:
        note(OK, "Server code", "installs, starts and has no PHP errors")


def flutter():
    """A line looks like:  error • message • lib/x.dart:12:5 • rule"""
    bad = re.findall(r"^\s*error • (.*?) • (.*?):(\d+):\d+ • ", open("analyze.txt", encoding="utf-8").read(), re.M)
    for text, path, line in bad[:40]:
        mark("error", path, line, text)
    note(STOP, "App code", f"{len(bad)} error(s) in {names(p for _, p, _ in bad)}" if bad else "could not be checked")


# Projects whose app tests already had failures when this check started (January 2027).
# There they are shown, but don't stop a change. Take a project off once all its tests pass.
OLD_FAILURES = {"game-sarthi"}


def tests():
    """Ends with an error if failing tests must stop the change"""
    text = open("tests.txt", encoding="utf-8", errors="replace").read()
    if os.environ["CODE"] == "0":
        note(OK, "App tests", "all passed")
        return
    failed = re.findall(r"❌ (\S+_test\.dart): (.*) \(failed\)", text)
    count = re.search(r"(\d+) tests? passed, (\d+) failed", text)
    detail = f"{count.group(2)} of {int(count.group(1)) + int(count.group(2))} failed" if count else "failed"
    for path, test in failed[:20]:
        mark("warning", os.path.relpath(path), 1, f"This test fails: {test}")
    if failed:
        detail += f", in {names(os.path.basename(path) for path, _ in failed)}"
    if os.environ.get("GITHUB_REPOSITORY", "").split("/")[-1] in OLD_FAILURES:
        note(WARN, "App tests", detail + ". Some failed before, so this doesn't stop the change")
        return
    note(STOP, "App tests", detail)
    sys.exit(1)


# --------------------------------------------------------------------- result

def result():
    steps = {k: v["outcome"] for k, v in json.loads(os.environ["STEPS"]).items()}
    rows = [json.loads(r) for r in open(NOTES, encoding="utf-8")] if os.path.exists(NOTES) else []
    said = {r[1] for r in rows}
    for step, what, good, bad in (  # steps that can't write their own line
        ("look", "Project", "", "could not be read"),
        ("safety", "Safety", "", "could not finish, see the log"),
        ("flutter-setup", "App code", "", "the app's packages could not be installed"),
        ("flutter-analyze", "App code", "no errors", "has errors"),
        ("flutter-tests", "App tests", "all passed", "could not run, see the log"),
        ("flutter-web", "Web version", "builds", "does not build, see the log"),
        ("laravel-setup", "Server code", "", "could not be installed or started, see the log"),
        ("node", "Website code", "", "could not finish, see the log"),
    ):
        outcome = steps.get(step, "skipped")
        if what not in said and outcome != "skipped" and (good or outcome != "success"):
            rows.append([OK, what, good] if outcome == "success" else [STOP, what, bad])
            said.add(what)
    bad = any(r[0] == STOP for r in rows) or any(o in ("failure", "cancelled") for o in steps.values())
    table = [f"## {STOP} Not ready yet" if bad else f"## {OK} Code check passed", "", "| | What | Result |", "|---|---|---|"]
    table += [f"| {icon} | {what} | {detail.replace('|', '/')} |" for icon, what, detail in rows]
    if bad:
        table += ["", "Each problem is marked on its line in **Files changed**. Push the fix to the same branch and the check runs again by itself."]
    text = "\n".join(table) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {f.__name__: f for f in (look, safety, node, php, flutter, tests, result)}[sys.argv[1]]()
