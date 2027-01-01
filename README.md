# Swad-Sangam shared settings

Every project in Swad-Sangam uses this repo automatically. It holds the checks
and forms that should be the same everywhere, so they are written once, here.

**Keep this repo public.** GitHub only shares it with the other projects while
it is public. Nothing secret belongs here.

## How a change travels

| Step | What happens | Who |
|---|---|---|
| 1. Push to a branch | The **code check** runs by itself | GitHub |
| 2. Open a pull request | The full check runs, and **Claude** reads the change and writes what it found | GitHub, Claude |
| 3. Approve | Only after both look good | Owner |
| 4. Merge to `main` | The test version updates (in projects with a deploy file) | GitHub |
| 5. Publish a release | The live version updates | Owner |

## What the code check looks at

| What | Every push | Pull request |
|---|---|---|
| Passwords and keys saved in the code | yes | yes |
| Firebase data left open to everyone | yes | yes |
| Broken files, half finished merges | yes | yes |
| Websites and server code: install, type check, tests, build | yes | yes |
| Flutter apps: code errors, tests, web version | | yes |

It works out by itself what kind of project it is. Only new problems stop a
change; old ones never block new work.

## The check is red. What now?

Open the pull request, then **Files changed**: every problem is marked on its
line. Push the fix to the same branch and the check runs again by itself.

- **Password or key found:** change that key first, because it stays in the
  history. Then keep the new one in the server settings or GitHub Secrets.
  Not a real password? Put `gitleaks:allow` in a comment at the end of the line.
- **The check doesn't start:** the branch is older than the check. Press
  **Update branch** in the pull request.

## New projects

Nothing to do. A new project gets the check by itself the night after it is
created. To have it right away: **Actions**, **New workflow**,
**Swad Sangam: code check**, **Commit changes**.

## Files

| File | What it is |
|---|---|
| `.github/workflows/check.yml` | The check: the steps |
| `check/check.py` | The check: what it looks for, in plain words |
| `workflow-templates/` | The short file each project has as `.github/workflows/code-check.yml` |
| `.github/pull_request_template.md` | The form for every pull request |
| `.github/ISSUE_TEMPLATE/task.yml` | The form for every task |

To try a change to the check before everyone gets it, push it to a branch here
and add `with: check-version: that-branch` to one project's `code-check.yml`.
