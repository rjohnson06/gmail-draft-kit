# Gmail Draft Kit

A small Python script that creates **Gmail draft emails with file attachments**,
via the Gmail API. It can draft a brand-new email or a reply that threads into an
existing conversation. You review every draft in Gmail and hit send yourself —
the script never sends or deletes mail.

It pairs well with [Claude Code](https://claude.com/claude-code): describe the
email you want and the file to attach, and Claude can fill in the drafts for you;
this script turns them into ready-to-send drafts with the attachment.

The reason a script is needed at all: most Gmail integrations can't attach a
local file — they'd need the whole file inlined as base64. This script reads each
file from disk and attaches it natively.

## What you'll end up with

- One draft per entry, sitting in your Gmail **Drafts**, each:
  - addressed (and optionally cc'd) to whoever you specify,
  - with one or more files attached as real attachments,
  - optionally threaded into an existing conversation (a reply),
  - signed with your optional signature.
- Nothing is ever sent automatically. You read and send each one.

## Requirements

- Python 3.9+
- A Google account (Gmail)
- Packages: `pip install -r requirements.txt`

## One-time setup

### 1. Install deps

```bash
pip install -r requirements.txt
```

### 2. Create a Google OAuth client (the fiddly part — do it once)

The script needs permission to talk to *your* Gmail. Google issues that via an
OAuth "Desktop app" client:

1. Go to <https://console.cloud.google.com/> and create a project (any name).
2. **APIs & Services → Library →** search "Gmail API" → **Enable**.
3. **APIs & Services → OAuth consent screen:**
   - User type: **External**.
   - Fill in app name + your email where required; optional fields can be skipped.
   - **Test users:** add the Gmail address you'll be drafting from. (While the
     app is in "Testing", only listed test users can authorize it — that's fine.)
4. **APIs & Services → Credentials → Create credentials → OAuth client ID:**
   - Application type: **Desktop app** → Create → **Download JSON**.
5. Save that downloaded file in this folder as **`credentials.json`**.

> Why Desktop app? It uses a localhost redirect, which is what the consent flow
> expects. A "Web" client gives a `redirect_uri_mismatch` error — make a Desktop
> one instead.

### 3. Authenticate (one time)

```bash
python gmail_drafts.py auth
```

This opens a browser, asks you to grant access, then caches a `token.json` so you
won't log in again. (You may see an "unverified app" warning because it's your
own personal client — continue past it.)

## Everyday use

1. **Set your signature** (optional): edit `SIGNATURE` near the top of
   `gmail_drafts.py`, or set it to `""`.
2. **Define the drafts.** Edit the `DRAFTS` list in `gmail_drafts.py`. Each entry:

   | field | required | meaning |
   |-------|----------|---------|
   | `key` | yes | short nickname, used with `--only` / `--skip` |
   | `to` | yes | recipient address, or a list of addresses |
   | `subject` | yes | the subject line |
   | `body` | yes | plain-text body (signature is appended automatically) |
   | `cc` | no | address or list of addresses |
   | `attachments` | no | list of file paths — names in this folder, or absolute paths |
   | `reply_to_id` | no | a Gmail message id to reply to (threads the draft); omit for a new email |

3. **Preview** (no API calls):
   ```bash
   python gmail_drafts.py list
   ```
4. **Create the drafts:**
   ```bash
   python gmail_drafts.py create                # all of them
   python gmail_drafts.py create --only example # just one, by its key
   python gmail_drafts.py create --skip a,b     # all except these keys
   ```
5. Open Gmail → **Drafts**, review, and send.

### Replying to an existing email

Set `reply_to_id` to the Gmail message id of the email you're replying to, and
keep `subject` as `Re: <original subject>`. The draft will land in the same
conversation with the correct threading headers. If you use Claude, ask it to
find the message id for you ("what's the message id of the email from <person>?").

## Safety notes

- **Scope is `gmail.modify`** — read mail + create/delete *drafts*. It cannot
  send mail or permanently delete messages.
- **`credentials.json` and `token.json` are secrets.** They're git-ignored.
  Don't commit or share them — anyone with them can act on your Gmail.

## Files

| File | What it is |
|------|------------|
| `gmail_drafts.py` | The script. Edit the config block + `DRAFTS` list at the top. |
| `requirements.txt` | Python dependencies. |
| `credentials.json` | **You provide this** — your OAuth client from Google Cloud. Git-ignored. |
| `token.json` | Created on first `auth`. Git-ignored. |
| `CLAUDE.md` | Notes for Claude Code, if you use it to drive this. |

## Troubleshooting

- **`invalid_grant: Token has been expired or revoked`** — delete `token.json`
  and run `python gmail_drafts.py auth` again. (The script also auto-falls-back
  to a fresh login if a refresh fails.)
- **`redirect_uri_mismatch`** — your OAuth client is a "Web" type; create a
  **Desktop app** client instead and replace `credentials.json`.
- **`access_denied` / app blocked** — add your Gmail address as a **Test user**
  on the OAuth consent screen.
- **Unicode errors in the console (Windows)** — the script forces UTF-8 output;
  if you still hit issues, use Windows Terminal rather than the legacy console.
