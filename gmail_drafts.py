#!/usr/bin/env python3
"""
Create Gmail draft emails — with file attachments — via the Gmail API.

Why this exists: most Gmail integrations can't attach a local file (they'd need
the whole file inlined as a giant base64 string). This script reads each file
from disk and attaches it natively. It can draft a brand-new email or a reply
that threads into an existing conversation. It only ever creates DRAFTS — the
scope it requests (gmail.modify) can read mail and create/delete drafts, but it
cannot send mail or permanently delete messages.

Usage:
    python gmail_drafts.py auth                 # one-time: opens a browser for consent, caches token.json
    python gmail_drafts.py list                 # show the configured drafts (no API calls)
    python gmail_drafts.py create               # create all drafts (with attachments)
    python gmail_drafts.py create --only mykey  # just one (by its "key")
    python gmail_drafts.py create --skip a,b    # create all except these keys

Files used (all in this folder unless you give absolute paths):
    credentials.json    OAuth client downloaded from Google Cloud Console (you provide this)
    token.json          cached auth token, created on first `auth` (git-ignored)
    <attachments>        any files you reference in a draft's "attachments" list

See README.md for the full one-time Google Cloud setup.
"""
import argparse
import base64
import mimetypes
import os
import sys
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email import encoders

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# ---------------------------------------------------------------------------
# EDIT THIS SECTION
# ---------------------------------------------------------------------------

# Optional text appended to the bottom of every draft body. Set to "" for none.
SIGNATURE = (
    "\n\n"
    "Best,\n"
    "Your Name"
)

# One entry per draft you want to create.
#
#   key          short nickname, used with --only / --skip
#   to           recipient address (string) or list of addresses
#   cc           (optional) address or list of addresses
#   subject      the subject line. For a reply, keep "Re: " + the original subject.
#   body         the plain-text body. SIGNATURE (above) is appended automatically.
#   attachments  (optional) list of file paths — names in this folder, or absolute paths
#   reply_to_id  (optional) a Gmail message id to reply to; the draft threads into
#                that conversation and copies the right In-Reply-To/References headers.
#                Leave it out (or None) to create a brand-new email.
#
# Tip: if you use Claude Code, ask it to fill in these entries for you — e.g.
# "draft a reply to the email from <person> and attach <file>".
DRAFTS = [
    {
        "key": "example",
        "to": "someone@example.com",
        "subject": "Files you asked for",
        "body": (
            "Hi <Name>,\n\n"
            "<Your message here.> The files are attached.\n\n"
            "Let me know if you need anything else."
        ),
        "attachments": ["example.pdf"],
        # "cc": ["other@example.com"],
        # "reply_to_id": "REPLACE_WITH_GMAIL_MESSAGE_ID",   # uncomment to make this a threaded reply
    },
]

# ---------------------------------------------------------------------------
# Usually no need to edit below here.
# ---------------------------------------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
# gmail.modify = read originals (for threading) + create drafts. No send, no permanent delete.
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
TOKEN_PATH = os.path.join(HERE, "token.json")
CREDENTIALS_PATH = os.path.join(HERE, "credentials.json")


def _as_list(value):
    if not value:
        return []
    return [value] if isinstance(value, str) else list(value)


def _resolve(path):
    """Allow attachment paths relative to this folder, or absolute."""
    return path if os.path.isabs(path) else os.path.join(HERE, path)


def get_service():
    """Load cached creds, refresh if possible, otherwise run the browser consent flow."""
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                # Token was revoked/expired beyond refresh — fall through to fresh consent.
                creds = None
        if not creds or not creds.valid:
            if not os.path.exists(CREDENTIALS_PATH):
                sys.exit(
                    f"Missing {CREDENTIALS_PATH}\n"
                    "Download your OAuth client (Desktop app) from Google Cloud Console "
                    "and save it here as credentials.json. See README.md."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def _attach_file(msg, path):
    full = _resolve(path)
    if not os.path.exists(full):
        sys.exit(f"Attachment not found: {full}")
    ctype, _ = mimetypes.guess_type(full)
    maintype, subtype = (ctype.split("/", 1) if ctype else ("application", "octet-stream"))
    with open(full, "rb") as f:
        part = MIMEBase(maintype, subtype)
        part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header("Content-Disposition", "attachment", filename=os.path.basename(full))
    msg.attach(part)


def build_message(service, d):
    """Build a MIME draft (optionally threaded); return (raw, threadId or None)."""
    thread_id = None
    msg = MIMEMultipart()
    msg["To"] = ", ".join(_as_list(d["to"]))
    if d.get("cc"):
        msg["Cc"] = ", ".join(_as_list(d["cc"]))
    msg["Subject"] = d["subject"]

    reply_id = d.get("reply_to_id")
    if reply_id:
        orig = (
            service.users().messages()
            .get(userId="me", id=reply_id, format="metadata",
                 metadataHeaders=["Message-ID", "Subject"])
            .execute()
        )
        thread_id = orig["threadId"]
        headers = {h["name"].lower(): h["value"] for h in orig["payload"]["headers"]}
        orig_msgid = headers.get("message-id")
        if orig_msgid:
            msg["In-Reply-To"] = orig_msgid
            msg["References"] = orig_msgid

    msg.attach(MIMEText(d["body"] + SIGNATURE, "plain", "utf-8"))
    for path in _as_list(d.get("attachments")):
        _attach_file(msg, path)

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return raw, thread_id


def cmd_auth(_args):
    get_service()
    print("Authenticated. Token cached at token.json")


def cmd_list(_args):
    for d in DRAFTS:
        kind = "reply" if d.get("reply_to_id") else "new"
        files = ", ".join(_as_list(d.get("attachments"))) or "(no attachments)"
        to = ", ".join(_as_list(d["to"]))
        print(f"  {d['key']:<16} [{kind:<5}] -> {to:<32} {d['subject']}  | {files}")


def cmd_create(args):
    skip = {s.strip() for s in (args.skip or "").split(",") if s.strip()}
    if args.only and not any(d["key"] == args.only for d in DRAFTS):
        sys.exit(f"No draft with key '{args.only}'. Keys: {[d['key'] for d in DRAFTS]}")
    service = get_service()
    targets = [
        d for d in DRAFTS
        if (not args.only or d["key"] == args.only) and d["key"] not in skip
    ]
    for d in targets:
        raw, thread_id = build_message(service, d)
        body = {"message": {"raw": raw}}
        if thread_id:
            body["message"]["threadId"] = thread_id
        draft = service.users().drafts().create(userId="me", body=body).execute()
        n = len(_as_list(d.get("attachments")))
        print(f"  [ok] {d['key']:<16} draft {draft['id']} -> {', '.join(_as_list(d['to']))} "
              f"({n} attachment{'s' if n != 1 else ''})")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    except Exception:
        pass
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth").set_defaults(func=cmd_auth)
    sub.add_parser("list").set_defaults(func=cmd_list)
    c = sub.add_parser("create")
    c.add_argument("--only", help="create only the draft with this key")
    c.add_argument("--skip", help="comma-separated keys to skip")
    c.set_defaults(func=cmd_create)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
