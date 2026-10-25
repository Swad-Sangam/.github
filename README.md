# Swad-Sangam shared settings

Every repo in Swad-Sangam uses this repo automatically. It holds the rules and
checks that should be the same everywhere, so they are written once, here.

**Keep this repo public.** GitHub only applies the pull request and task
templates from a public `.github` repo. Nothing secret belongs here. Secrets
and the owner's reports live in the private `nightly-checking` repo.

## What's here

| What | File | What it does |
|---|---|---|
| Pull request form | `.github/pull_request_template.md` | Every new pull request starts with Task, Result, Proof, Risk, Checked |
| Task form | `.github/ISSUE_TEMPLATE/task.yml` | New issues ask for Goal, Done when, Deadline |
| Flutter check | `.github/workflows/flutter-check.yml` | Finds code errors in every pull request of a Flutter app |
| Laravel check | `.github/workflows/laravel-check.yml` | Finds PHP errors in every pull request of a backend |
| One-click setup | `workflow-templates/` | Adds the right check to a new repo from its Actions tab |

## How the checks reach each app

Each app repo has one short file, `.github/workflows/code-check.yml`, that
points to the shared check here. That file never needs changing. To improve a
check for every app at once, edit the shared file in this repo.

Results show as a green tick or red cross on every commit and pull request,
and the morning report in Google Chat says which apps are broken.

## Adding the check to a new repo

1. Open the new repo on GitHub and click **Actions**.
2. Click **New workflow** and find **Swad Sangam: Flutter code check**
   (or **Laravel code check** for a backend).
3. Click **Configure**, then **Commit changes**.

## The two Swad-Sangam setup repos

| Repo | Visibility | Job |
|---|---|---|
| `.github` (this one) | Public | Templates and shared checks for developers |
| `nightly-checking` | Private | 3 AM Claude report to Google Chat, with its secrets |
