# Contributing

**One issue, one branch, one pull request. Nobody pushes to `main`.**

## Work on an issue

```bash
git switch main
git pull
git switch -c be-02-free-slots

# make your changes and run the tests

git status
git add path/to/changed-file
git commit -m "BE-02: find free slots by area and skill"
git push -u origin be-02-free-slots
```

Then open a pull request and write `Closes #12` (your issue number) in the description.

## A pull request needs

- [ ] One issue only
- [ ] Passing tests
- [ ] A new test for a new rule or a fixed bug
- [ ] A screenshot if a screen changed
- [ ] One approval from a teammate

See "Who reviews whom" in ROLE-GUIDES.md. Nobody approves their own pull request.

## Code rules

1. The AI never calculates a total or writes to the database directly.
2. Every tool checks its own inputs. Don't trust the AI's values.
3. Prompt changes need evaluation results from before and after in the pull request.
4. Change `docs/API.md` before changing an API.
5. Show customer text as plain text, never as raw HTML.
6. Database changes go through an Alembic migration. The steps are in `backend/app/db/AGENTS.md`.

## Never commit

- `.env` files, keys or passwords
- Real names, phone numbers, addresses or chats
- Database backups

If you commit a key, tell the team immediately and replace the key. Deleting the file is not enough, because it stays in the Git history.

## Merge conflicts

Run `git merge --abort` to go back safely, then ask the person who last changed the file.

## Using AI coding tools

They are welcome. Point yours at `AGENTS.md` in the main folder, then at the one in the folder you are changing. Claude Code reads them by itself. Read every line before committing, run the tests, and never paste keys or customer data into them.
