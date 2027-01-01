# Swad-Sangam shared settings

Every project in Swad-Sangam uses this repo automatically. It holds the checks
and forms that should be the same everywhere, so they are written once, here.

**Keep this repo public.** GitHub only shares it with the other projects while
it is public. Nothing secret belongs here.

## How a change travels

| Step | What happens | Who |
|---|---|---|
| 1. Push to a branch and open a pull request | The **code check** runs by itself, and again after every push | GitHub |
| 2. Code review | **Claude** reads the change and writes what it found in the pull request | Claude |
| 3. Approve | Only after both look good | Owner |
| 4. Merge to `main` | The test version updates (in projects with a deploy file) | GitHub |
| 5. Publish a release | The live version updates | Owner |

Open the pull request on the first day, as a draft. Then every push is checked
while you work, and not only at the end.

## What the code check looks at

- Passwords and keys saved in the code
- Firebase data left open to everyone
- Broken files and half finished merges
- Websites and server code: install, type check, tests, build
- Flutter apps: code errors, tests, web version
- Laravel backends: install, start once, PHP errors

It works out by itself what kind of project it is. Only new problems stop a
change; old ones never block new work.

## The check is red. What now?

Open the pull request, then **Files changed**: every problem is marked on its
line. Push the fix to the same branch and the check runs again by itself.

**Password or key found?** Change that key first, because it stays in the
history. Then take it out of the code and keep the new one in the server
settings or GitHub Secrets. Not a real password? Put `gitleaks:allow` in a
comment on that line.

## New projects

Nothing to do. An organisation rule runs the check on every pull request of
every project, from the first day.

## Files

| File | What it is |
|---|---|
| `.github/workflows/check.yml` | The check: the steps |
| `check/check.py` | The check: what it looks for, in plain words |
| `.github/workflows/flutter-check.yml`, `laravel-check.yml`, `workflow-templates/` | How older projects start the same check themselves. They also run it on `main`, for the morning report |
| `.github/pull_request_template.md` | The form for every pull request |
| `.github/ISSUE_TEMPLATE/task.yml` | The form for every task |
