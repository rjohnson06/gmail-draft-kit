# Gmail Recruiter Draft Kit — notes for Claude

This repo turns recruiter emails into **Gmail reply-drafts with the user's
resume attached**. You (Claude) help by reading the inbox, identifying genuine
recruiter outreach, and writing the reply bodies; `gmail_drafts.py` creates the
actual drafts with the attachment.

## How it works

- `gmail_drafts.py` talks to the Gmail API with the `gmail.modify` scope: it can
  read mail and create/delete **drafts** only. It cannot send or permanently
  delete mail.
- The replies live in the `DRAFTS` list at the top of `gmail_drafts.py`. Each
  entry: `key`, `to`, `subject`, `orig_id` (the recruiter message id you're
  replying to), and `body`.
- A draft is threaded to `orig_id` so it appears in the right conversation.

## Typical workflow

1. Search the user's Gmail for unanswered recruiter emails (skip job-board
   alerts, ATS auto-confirmations, and rejections — only genuine personal
   outreach from a recruiter).
2. For each one, read the original message and draft a tailored `body`. Pull the
   recruiter's name, the role, and the requirements from their email.
3. Fill in `to`, `subject` (keep `Re: ` + their subject so it threads), and
   `orig_id` (the Gmail message id of their email).
4. Add/replace entries in the `DRAFTS` list, then run:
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

## Content rules

- Only share details the recruiter asked for and that are safe (location, rate,
  work authorization, contact). **Never** put SSN, full date of birth, or other
  sensitive identifiers in a draft — those belong only in secure onboarding
  forms after an offer.
- Keep the tone professional and concise; tie the user's background to what the
  recruiter listed.
