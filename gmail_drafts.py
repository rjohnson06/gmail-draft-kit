#!/usr/bin/env python3
"""
Create Gmail reply-drafts with your resume attached, via the Gmail API.

Why this exists: most Gmail integrations can't attach a local file. This script
reads your resume (.docx or .pdf) straight from disk, attaches it natively, and
threads each reply to the recruiter's original message so it lands in the right
conversation. It only ever creates DRAFTS — the scope it requests (gmail.modify)
can read your mail and create drafts, but it cannot send mail or permanently
delete anything.

Usage:
    python gmail_drafts.py auth                 # one-time: opens a browser for consent, caches token.json
    python gmail_drafts.py list                 # show the configured drafts (no API calls)
    python gmail_drafts.py create               # create all drafts (with resume attached)
    python gmail_drafts.py create --only mykey  # just one (by its "key")
    python gmail_drafts.py create --skip a,b    # create all except these keys
    python gmail_drafts.py cleanup              # dry-run: list text-only recruiter drafts to delete
    python gmail_drafts.py cleanup --confirm    # actually delete them

Files used (all in this folder):
    credentials.json    OAuth client downloaded from Google Cloud Console (you provide this)
    token.json          cached auth token, created on first `auth` (git-ignored)
    <your resume file>  the document that gets attached (set RESUME_FILENAME below)

See README.md for the full one-time Google Cloud setup.
"""
import argparse
import base64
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

# Your resume file, sitting in this same folder. Word (.docx) or PDF both work.
RESUME_FILENAME = "MyResume.docx"

# This signature is appended to the bottom of every draft body.
SIGNATURE = (
    "\n\n"
    "Best,\n"
    "Your Name\n"
    "you@example.com | 555-555-5555"
)

# One entry per reply you want drafted. Each draft replies to `orig_id` (the
# recruiter's message id) so it threads into the right conversation.
#
# How to find orig_id: open the recruiter's email in Gmail, or ask Claude to
# look it up for you ("find the message id of the email from <recruiter>").
# The Gmail message id is the hex string Claude/the API returns for that message.
#
# Tip: let Claude draft the `body` text for each recruiter from the original
# email — that's what this kit is designed for. Keep the placeholders below as a
# template for the shape of an entry.
DRAFTS = [
    {
        "key": "example",                                  # short nickname, used with --only / --skip
        "to": "recruiter@example.com",                     # who the reply goes to
        "subject": "Re: Senior Software Engineer role",    # keep "Re: " + their subject so it threads
        "orig_id": "REPLACE_WITH_GMAIL_MESSAGE_ID",        # the recruiter message you're replying to
        "body": (
            "Hi <Recruiter>,\n\n"
            "Thanks for reaching out about the <role> — I'm interested. <One or two lines "
            "tying your background to what they listed.>\n\n"
            "A few quick details:\n"
            "- Current location: <city> (open to <onsite/hybrid/remote>)\n"
            "- Work authorization: <e.g. U.S. Citizen — no sponsorship required>\n"
            "- Rate: <$X/hr on W2 or C2C>\n\n"
            "My resume is attached. Happy to hop on a call — what times work for you?"
        ),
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
RESUME_PATH = os.path.join(HERE, RESUME_FILENAME)

# MIME type for the attachment, picked from the resume's extension.
_MIME_BY_EXT = {
    ".docx": ("application", "vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ".pdf": ("application", "pdf"),
    ".doc": ("application", "msword"),
}


def _resume_mime():
    ext = os.path.splitext(RESUME_PATH)[1].lower()
    return _MIME_BY_EXT.get(ext, ("application", "octet-stream"))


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


def build_reply(service, d):
    """Build a threaded MIME reply with the resume attached; return (raw, threadId)."""
    orig = (
        service.users()
        .messages()
        .get(userId="me", id=d["orig_id"], format="metadata",
             metadataHeaders=["Message-ID", "Subject"])
        .execute()
    )
    thread_id = orig["threadId"]
    headers = {h["name"].lower(): h["value"] for h in orig["payload"]["headers"]}
    orig_msgid = headers.get("message-id")

    msg = MIMEMultipart()
    msg["To"] = d["to"]
    msg["Subject"] = d["subject"]
    if orig_msgid:
        msg["In-Reply-To"] = orig_msgid
        msg["References"] = orig_msgid
    msg.attach(MIMEText(d["body"] + SIGNATURE, "plain", "utf-8"))

    with open(RESUME_PATH, "rb") as f:
        part = MIMEBase(*_resume_mime())
        part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition", "attachment", filename=os.path.basename(RESUME_PATH)
    )
    msg.attach(part)

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return raw, thread_id


def _addrs(value):
    import re
    return {a.lower() for a in re.findall(r"[\w.+-]+@[\w.-]+", value or "")}


def _has_resume(payload):
    """True only if a resume-type file is attached — ignores inline images like email logos."""
    name = (payload.get("filename") or "").lower()
    if name.endswith((".docx", ".pdf", ".doc")):
        return True
    return any(_has_resume(p) for p in (payload.get("parts") or []))


def cmd_auth(_args):
    get_service()
    print("Authenticated. Token cached at token.json")


def cmd_list(_args):
    for d in DRAFTS:
        print(f"  {d['key']:<16} -> {d['to']:<32} {d['subject']}")


def cmd_create(args):
    if not os.path.exists(RESUME_PATH):
        sys.exit(f"Resume not found: {RESUME_PATH}  (set RESUME_FILENAME at the top of this script)")
    skip = {s.strip() for s in (args.skip or "").split(",") if s.strip()}
    if args.only and not any(d["key"] == args.only for d in DRAFTS):
        sys.exit(f"No draft with key '{args.only}'. Keys: {[d['key'] for d in DRAFTS]}")
    service = get_service()
    targets = [
        d for d in DRAFTS
        if (not args.only or d["key"] == args.only) and d["key"] not in skip
    ]
    for d in targets:
        raw, thread_id = build_reply(service, d)
        draft = (
            service.users()
            .drafts()
            .create(userId="me", body={"message": {"raw": raw, "threadId": thread_id}})
            .execute()
        )
        print(f"  [ok] {d['key']:<16} draft {draft['id']} -> {d['to']} (resume attached)")


def cmd_cleanup(args):
    """Delete OLD text-only drafts to the same recruiters, keeping the ones with the resume attached."""
    service = get_service()
    recruiters = {d["to"].lower() for d in DRAFTS}
    stubs = service.users().drafts().list(userId="me", maxResults=500).execute().get("drafts", [])
    keepers, candidates = [], []
    for stub in stubs:
        dft = service.users().drafts().get(userId="me", id=stub["id"], format="full").execute()
        payload = dft["message"]["payload"]
        headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
        to = _addrs(headers.get("to")) & recruiters
        if not to:
            continue  # leave unrelated drafts completely alone
        row = (stub["id"], ",".join(sorted(to)), headers.get("subject", "")[:48])
        (keepers if _has_resume(payload) else candidates).append(row)

    print(f"KEEP (resume attached): {len(keepers)}")
    for r in keepers:
        print(f"   keep  {r[1]:<32} {r[2]}")
    print(f"DELETE (no attachment): {len(candidates)}")
    for r in candidates:
        print(f"   del   {r[1]:<32} {r[2]}")

    if not args.confirm:
        print(f"\nDry run — nothing deleted. Re-run with --confirm to delete these {len(candidates)}.")
        return
    for r in candidates:
        service.users().drafts().delete(userId="me", id=r[0]).execute()
    print(f"\nDeleted {len(candidates)} old drafts. {len(keepers)} keepers remain.")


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
    c.add_argument("--skip", help="comma-separated keys to skip (e.g. already-created ones)")
    c.set_defaults(func=cmd_create)
    cl = sub.add_parser("cleanup")
    cl.add_argument("--confirm", action="store_true", help="actually delete (default is dry-run)")
    cl.set_defaults(func=cmd_cleanup)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
