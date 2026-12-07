# Security checklist for client work

A solo operator's baseline. It is proportionate to a small pilot with aggregate figures. It is **not** a certification, and larger buyers may ask for more.

## One time
- [ ] FileVault (full-disk encryption) is on, with a strong login password and automatic screen lock
- [ ] Multi-factor sign-in on GitHub, the Anthropic console, email and your password manager
- [ ] Client runs live outside the code folder: add `export PM_RUNS_DIR=~/ClientRuns` to `~/.zshrc`
- [ ] A separate API key for client work, with a monthly spend limit
- [ ] Backups of client folders are encrypted, or client folders are excluded from backups and cloud sync
- [ ] A one-page plan for a lost or stolen laptop: remote wipe, change passwords, rotate keys, notify clients within the agreed window
- [ ] Run `bash scripts/preflight_security.sh` and fix every FAIL

## Before each engagement
- [ ] Agreement signed (see `docs/pilot-agreement-outline.md`)
- [ ] Data-handling statement sent, with every [bracket] resolved
- [ ] Run `bash scripts/preflight_security.sh` again
- [ ] The client sends their file through an access-limited link, not a public one

## During
- [ ] Run the pipeline with `--client "Name"`. It saves to `$PM_RUNS_DIR/<name>/<date>/` and records a delete-after date
- [ ] Do not paste client figures into consumer chat tools, shared documents or screenshots
- [ ] Do not commit anything from the client folder to git

## At the end
- [ ] Deliver, then delete: `python scripts/purge_client_data.py --client "Name"` shows what would be removed, and adding `--yes` deletes it and writes a confirmation for the client
- [ ] Delete the original file the client sent (Downloads, email, chat) and any copies
- [ ] Rotate or revoke the client-work API key if the engagement is over
- [ ] Weekly: `python scripts/purge_client_data.py --expired` to catch anything past its delete-after date

## If something goes wrong
1. Stop using the affected device or key. 2. Rotate keys and passwords. 3. Work out which client data was involved. 4. Notify those clients within the agreed window, saying what happened and what data was involved. 5. Write down what you changed.

## What this does not cover
SOC 2 or similar audits, regulated data (health, payments card data, children's data), and personal data of any kind. If a client's data is regulated or contains personal data, stop and get advice before continuing.
