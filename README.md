# Tradelink Declarations Auto — Setup Guide

Automated Trade Declaration assistant for Dwelica Limited.

---

## What This Does

This script runs in the background on your Windows PC. Every 15 minutes it checks your Gmail. When it finds an Import or Export declaration email, it:

1. Reads the data from the email or PDF attachments
2. Logs into Tradelink
3. Clones your last form and fills in the new details
4. Saves the form as a **Draft** (never submits)
5. Sends you a WhatsApp message with the form details

**You always review and click "Sign & Send" yourself.** The script never submits anything to the government.

---

## One-Time Setup (done by your developer)

### Step 1: Install Python
Download Python 3.10+ from https://python.org/downloads  
During installation, tick **"Add Python to PATH"**

### Step 2: Install the script
Open Command Prompt and run:
```
cd C:\tradelink-declarations-auto
pip install -r requirements.txt
playwright install chromium
```

### Step 3: Fill in your credentials
Copy `.env.example` to `.env` and fill in all values:

| Variable | Where to find it |
|---|---|
| TRADELINK_USERNAME | Your Tradelink login ID |
| TRADELINK_PASSWORD | Your Tradelink password |
| GMAIL_CREDENTIALS_PATH | Path to Google OAuth credentials file |
| GMAIL_TOKEN_PATH | Leave as default — the script creates this automatically after you approve Gmail access |
| TWILIO_ACCOUNT_SID | Your Twilio dashboard |
| TWILIO_AUTH_TOKEN | Your Twilio dashboard |
| TWILIO_WHATSAPP_FROM | Leave as default (Twilio's WhatsApp sandbox number) unless your developer set up a different Twilio WhatsApp sender |
| TWILIO_WHATSAPP_TO | Your WhatsApp number (format: whatsapp:+852XXXXXXXX) |
| EXCHANGE_RATE_API_KEY | From https://exchangerate-api.com (free account) |
| POLL_INTERVAL_MINUTES | How often the script checks Gmail, in minutes — default 15 is fine |
| IMPORT_SENDER | The email address Import declaration emails come from — pre-filled, only change if your developer says so |
| EXPORT_SUBJECT_KEYWORD | The subject-line keyword that identifies Export emails — pre-filled, only change if your developer says so |
| FALLBACK_USD_HKD_RATE | Backup exchange rate used only if the live rate lookup fails — pre-filled, no need to change |

### Step 4: Authorise Gmail (one time only)
Run:
```
python main.py
```
A browser window will open asking you to log in to Google and allow access.  
After you approve, close the browser. The script will save your token automatically.

### Step 5: Set up auto-start on Windows
1. Press **Win + R**, type `shell:startup`, press Enter
2. Right-click inside that folder → **New → Shortcut**
3. Target: `pythonw.exe C:\tradelink-declarations-auto\main.py`
4. Name it: `Tradelink Auto`

The script will now start automatically whenever you turn on your PC.

---

## Daily Use

**Nothing to do.** The script runs silently in the background.

- You will receive a WhatsApp message when a draft is ready to review
- Log into Tradelink, find the draft, review it, then click **Sign & Send**

---

## Important Notes

- **First time only:** Before running the script for the first time, make sure there is at least one Import declaration and one Export declaration already saved in Tradelink. The script clones the most recent one each time.
- **If something goes wrong:** You will receive a WhatsApp error message. The original email will still be in your Gmail (labelled `tradelink/failed`) so you can process it manually.
- **Audit log:** Every declaration (success or error) is logged to `logs/submissions.csv`. You can open this in Excel.

---

## Stopping the Script

Open Task Manager → find `pythonw.exe` → End Task.  
To restart: double-click the shortcut in the Startup folder, or restart your PC.

---

## Support

Contact your developer for assistance within 7 days of delivery.
