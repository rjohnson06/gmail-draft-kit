# Gmail Recruiter Draft Kit

A small Python script that creates **Gmail reply-drafts with your resume
attached**, threaded into the right conversation. You review every draft in
Gmail and hit send yourself — the script never sends or deletes mail.

It pairs well with [Claude Code](https://claude.com/claude-code): point Claude at
your inbox to find recruiter emails, have it write each reply, and this script
turns them into ready-to-send drafts with the attachment. (The reason a script
is needed at all: most Gmail integrations can't attach a local file — they'd
need the whole file inlined as base64. This script reads the file from disk and
attaches it natively.)

## What you'll end up with

- A draft reply per recruiter, sitting in your Gmail **Drafts**, each:
  - threaded to the original message (shows up in the same conversation),
  - with your resume attached as a real file,
  - signed with your name/contact.
- Nothing is ever sent automatically. You read and send each one.

## Requirements

- Python 3.9+
- A Google account (Gmail)
- Packages: `pip install -r requirements.txt`

## One-time setup

### 1. Get the code and install deps

```bash
pip install -r requirements.txt
```

### 2. Create a Google OAuth client (this is the fiddly part — do it once)

The script needs permission to talk to *your* Gmail. Google issues that via an
OAuth "Desktop app" client. Steps:

1. Go to <https://console.cloud.google.com/> and create a project (any name).
2. **APIs & Services → Library →** search "Gmail API" → **Enable**.
3. **APIs & Services → OAuth consent screen:**
   - User type: **External**.
   - Fill in app name + your email where required; you can skip optional fields.
   - **Scopes:** you don't have to add any here.
   - **Test users:** add the Gmail address you'll be drafting from. (While the
     app is in "Testing", only listed test users can authorize it — that's fine.)
4. **APIs & Services → Credentials → Create credentials → OAuth client ID:**
   - Application type: **Desktop app**.
   - Create, then **Download JSON**.
5. Save that downloaded file in this folder as **`credentials.json`**.

> Why Desktop app? It uses a localhost redirect, which is what the script's
> consent flow expects. If you accidentally make a "Web" client you'll get a
> `redirect_uri_mismatch` error — just create a Desktop one instead.

### 3. Add your resume

Drop your resume (`.docx` or `.pdf`) into this folder, then set
`RESUME_FILENAME` near the top of `gmail_drafts.py` to match its name.

### 4. Set your signature

Edit `SIGNATURE` near the top of `gmail_drafts.py` with your name and contact.

### 5. Authenticate (one time)

```bash
python gmail_drafts.py auth
```

This opens a browser, asks you to pick your Google account and grant access,
then caches a `token.json` so you won't have to log in again. (You may see an
"unverified app" warning because it's your own personal client — continue past
it.)

## Everyday use

1. **Write the replies.** Edit the `DRAFTS` list in `gmail_drafts.py` — one
   entry per recruiter (recipient, subject, the message id you're replying to,
   and the body). The file has an example entry showing the shape. If you use
   Claude, ask it to read each recruiter email and draft the `body` and fill in
   `to` / `subject` / `orig_id` for you.
2. **Preview the list** (no API calls):
   ```bash
   python gmail_drafts.py list
   ```
3. **Create the drafts:**
   ```bash
   python gmail_drafts.py create               # all of them
   python gmail_drafts.py create --only example # just one, by its key
   python gmail_drafts.py create --skip a,b     # all except these keys
   ```
4. Open Gmail → **Drafts**, review, and send.

### Finding `orig_id` (the message you're replying to)

`orig_id` is the Gmail message id of the recruiter's email. Easiest path: ask
Claude to find it ("what's the message id of the email from <recruiter>?").
The `create` command uses it to thread the reply and to copy the right
`In-Reply-To`/`References` headers.

### Cleaning up duplicate drafts

If you made text-only drafts earlier (e.g. via another tool) and want to keep
only the ones with the resume attached:

```bash
python gmail_drafts.py cleanup            # dry run — shows what it would delete
python gmail_drafts.py cleanup --confirm  # actually delete the text-only ones
```

It only ever touches drafts addressed to recipients in your `DRAFTS` list, and
keeps any draft that has a resume attached.

## Safety notes

- **Scope is `gmail.modify`** — read mail + create/delete *drafts*. It cannot
  send mail or permanently delete messages.
- **`credentials.json` and `token.json` are secrets.** They're git-ignored.
  Don't commit or share them — anyone with them can act on your Gmail drafts.
- Keep anything sensitive (e.g. SSN, full DOB) out of email bodies entirely.
  Recruiters don't need it at the outreach stage.

## Files

| File | What it is |
|------|------------|
| `gmail_drafts.py` | The script. Edit the config block + `DRAFTS` list at the top. |
| `requirements.txt` | Python dependencies. |
| `credentials.json` | **You provide this** — your OAuth client from Google Cloud. Git-ignored. |
| `token.json` | Created on first `auth`. Git-ignored. |
| `CLAUDE.md` | Notes for Claude Code, if you use it to drive this. |
| `<your resume>` | The file that gets attached. |

## Troubleshooting

- **`invalid_grant: Token has been expired or revoked`** — delete `token.json`
  and run `python gmail_drafts.py auth` again. (The script also auto-falls-back
  to a fresh login if a refresh fails.)
- **`redirect_uri_mismatch`** — your OAuth client is a "Web" type; create a
  **Desktop app** client instead and replace `credentials.json`.
- **`access_denied` / app blocked** — add your Gmail address as a **Test user**
  on the OAuth consent screen.
- **Unicode errors in the console (Windows)** — the script already forces UTF-8
  output; if you still hit issues, run in Windows Terminal rather than the
  legacy console.
