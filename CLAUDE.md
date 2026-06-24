# Gmail Draft Kit — notes for Claude

This repo creates **Gmail draft emails with file attachments**. You (Claude) help
by composing the emails and filling in the `DRAFTS` list; `gmail_drafts.py`
creates the actual drafts with the attachments.

## How it works

- `gmail_drafts.py` talks to the Gmail API with the `gmail.modify` scope: it can
  read mail and create/delete **drafts** only. It cannot send or permanently
  delete mail.
- The drafts live in the `DRAFTS` list at the top of `gmail_drafts.py`. Each
  entry supports: `key`, `to`, `subject`, `body`, optional `cc`, optional
  `attachments` (list of file paths), and optional `reply_to_id` (a Gmail message
  id — set it to thread the draft as a reply into that conversation; omit it for
  a brand-new email).

## Typical workflow

1. Figure out what the user wants drafted (a new email, or a reply to a specific
   message) and which file(s) to attach.
2. If it's a reply, find the Gmail message id of the email being replied to and
   put it in `reply_to_id`; keep `subject` as `Re: <original subject>`.
3. Add/replace entries in the `DRAFTS` list with `to`, `subject`, `body`, and
   `attachments`.
4. Run:
   ```
   python gmail_drafts.py create
   ```
5. Tell the user the drafts are ready in Gmail for review — they send them.

## Setup gotchas to watch for

- First-time auth needs an interactive browser, so the user must run
  `python gmail_drafts.py auth` themselves in a real terminal.
- If auth fails with `invalid_grant` (revoked/expired token), delete
  `token.json` and have the user run `auth` again.
- `credentials.json` (OAuth client) and `token.json` are secrets — never commit,
  print, or paste their contents.
- Attachment paths can be bare filenames (resolved against the repo folder) or
  absolute paths. Confirm the file exists before running `create`.
