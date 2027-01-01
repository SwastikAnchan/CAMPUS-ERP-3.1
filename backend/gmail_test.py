"""Gmail self-test. Only --app loads CampusERP and its database."""
import argparse
import os
from pathlib import Path
import getpass
import re
import smtplib
import ssl
import warnings
from email.message import EmailMessage


def send_once(address, password):
    address = address.strip().lower()
    password = password.replace(" ", "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.]*@gmail\.com", address, re.ASCII):
        raise ValueError("Enter one personal @gmail.com address, without aliases.")
    if not re.fullmatch(r"[a-zA-Z0-9]{16}", password):
        raise ValueError("Use the 16-character Google App Password.")
    msg = EmailMessage()
    msg["From"] = msg["To"] = address
    msg["Subject"] = "CampusERP | Gmail connection test"
    msg.set_content("CampusERP can send email through Gmail. This message contains no student information.")
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(address, password)
        server.send_message(msg, from_addr=address, to_addrs=[address])


def serve_local(address, password):
    # Set these in this process only, before importing any CampusERP modules.
    os.chdir(Path(__file__).resolve().parent)
    os.environ.update(EMAIL_TRANSPORT="gmail_self", SMTP_USER=address.strip().lower(),
                      SMTP_PASSWORD=password.replace(" ", ""))
    from app.core import email_delivery
    from app.core.config import settings
    import uvicorn

    if (settings.APP_ENV != "development" or settings.EMAIL_TRANSPORT != "gmail_self"
            or not getattr(email_delivery, "self_mode", lambda: False)()
            or not email_delivery.self_recipient(address)):
        raise SystemExit("Startup blocked. Install both backend files and use a local development database.")
    print("Local Gmail self-test active. Only new emails to your Gmail can leave this server.")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)


def main():
    parser = argparse.ArgumentParser(description="Send one test to your own Gmail account.")
    parser.add_argument("--app", action="store_true", help="After Gmail accepts the test, run CampusERP locally in gmail_self mode.")
    args = parser.parse_args()
    try:
        email = input("Your own Gmail address (sender and only recipient): ")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Google App Password (hidden): ")
        send_once(email, password)
    except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
        print("Cancelled. Use a VS Code terminal with hidden password input.")
    except ValueError as exc:
        print(exc)
    except smtplib.SMTPAuthenticationError:
        print("Gmail rejected sign-in. Check the address, 2-Step Verification and App Password.")
    except (OSError, smtplib.SMTPException) as exc:
        print("SMTP error:", type(exc).__name__, "Check Gmail and your connection to port 587.")
    else:
        print("Gmail accepted the test. Check Inbox, Sent, All Mail and Spam.")
        if args.app:
            serve_local(email, password)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
