# Email MCP Server

A FastMCP-based MCP server for sending transactional emails via **Gmail SMTP**.

## Features

- **`send_email`** — Send a single email with plain-text and/or HTML body.
- **`send_email_batch`** — Send up to 20 emails in one call; each sends independently.
- **Daily limit** — Configurable hard cap via `MAX_EMAILS_PER_DAY` (resets on restart).
- **Audit log** — Every send attempt is logged (timestamp, domain only, subject) to `sent_log.jsonl`.
- **Safe by default** — Email validation, no wildcard aliases, clean error messages.

## Prerequisites

- Python 3.11+
- A Gmail account with an [App Password](https://myaccount.google.com/apppasswords) enabled

### Generate a Gmail App Password

1. Go to https://myaccount.google.com/apppasswords
2. If prompted, sign in and turn on **2-Step Verification** (required for App Passwords).
3. At the bottom, select **Mail** and **Windows Computer** (or any device name).
4. Click **Generate**.
5. Copy the 16-character password (e.g. `xxxx xxxx xxxx xxxx`).

> **Never use your regular Gmail password.** Always use an App Password.

## Setup

```bash
uv venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

pip install -r requirements.txt

cp .env.example .env
# Edit .env with your Gmail address and App Password
```

## Run

```bash
python server.py
```

## Register with Claude Desktop

Add to your `claude_desktop_config.json` (`%APPDATA%\Claude\claude_desktop_config.json` on Windows):

```json
{
  "mcpServers": {
    "email": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "C:\\path\\to\\email_mcp",
        "server.py"
      ]
    }
  }
}
```

Replace `C:\\path\\to\\email_mcp` with the absolute path to this project.

## Register with Cursor

1. Cursor Settings → **MCP** → **Add new MCP server**
2. Name: `email`
3. Type: `command`
4. Command: `uv run --directory C:\path\to\email_mcp server.py`
5. Save

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `GMAIL_ADDRESS` | Yes | — | Your full Gmail address |
| `GMAIL_APP_PASSWORD` | Yes | — | 16-char Gmail App Password |
| `MAX_EMAILS_PER_DAY` | No | `50` | Hard daily email cap |

## Responsible Use

This tool is designed for **transactional and personal email only** (e.g. password resets, notifications, confirmations). Do not use it for:

- Bulk marketing or newsletters
- Unsolicited outreach (spam)
- Sending to recipients who have not consented

Gmail's ToS prohibit spam and require recipients to have opted in.
