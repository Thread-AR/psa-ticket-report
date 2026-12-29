# Thread ticket volume report (PSA scripts)

This folder contains **local scripts** that MSPs run on their own computer to pull **ticket counts per customer** from ConnectWise Manage, Autotask, or HaloPSA. Thread uses that summary during sales discovery to size a license recommendation.

**Nothing is sent to Thread automatically.** The scripts only talk to **your** PSA using API credentials **you** create. Results are saved as files on your machine. You choose what to email or upload to your Thread contact.

These scripts do **not** calculate license counts — they only produce anonymized ticket volumes.

## What you get

After a successful run you will have **two CSV files** in the folder where the script ran:

| File | Safe to share with Thread? | Contents |
|------|----------------------------|----------|
| `thread_ticket_report.csv` | **Yes** — this is the one to send | Anonymized labels (`Customer 001`, …), total ticket count, optional **per-month** columns |
| `local_only_customer_mapping.csv` | **No — keep on your PC** | Maps each label back to the real customer name |

The report title includes your MSP name (see `--msp-name` below). Customer names are sorted by ticket volume (highest first), then relabeled.

## Choose your PSA

| PSA | Folder | Typical admin time to set up API access |
|-----|--------|----------------------------------------|
| ConnectWise Manage | [`connectwise/`](connectwise/README.md) | ~8 minutes |
| Autotask | [`autotask/`](autotask/README.md) | ~10 minutes |
| HaloPSA | [`halo/`](halo/README.md) | ~8 minutes |

You need **admin rights** in your PSA to create a read-only API user. If you cannot see the menus below, ask your PSA administrator to either do the setup or grant you temporary admin access.

---

## One-time setup (all PSAs)

### 1. Install Python

You only need to do this once.

**Open a terminal**

- **Windows:** Start menu → type `PowerShell` or `Command Prompt` → Enter  
- **macOS:** Press ⌘+Space → type `Terminal` → Enter  

**Check if Python is already installed**

- **Windows:** `python --version`  
- **macOS:** `python3 --version`  

You want **3.9 or newer**. If you see a version number, skip to step 2.

**If Python is missing**

1. Download from [python.org/downloads](https://www.python.org/downloads/).  
2. Run the installer.  
   - **Windows:** On the first screen, check **“Add python.exe to PATH”** before clicking Install.  
   - **macOS:** Default options are fine.  
3. Close and reopen the terminal, then run the version command again.

### 2. Download this tool

1. On GitHub, open this repository.  
2. Click the green **Code** button → **Download ZIP**.  
3. Unzip the file (usually in Downloads). Remember where it is.

### 3. Install Python packages

In the terminal, go to the unzipped folder. Tip: type `cd ` (with a space), then **drag the folder** into the terminal window and press Enter.

**Windows**

```text
python -m pip install -r requirements.txt
```

**macOS**

```text
python3 -m pip install -r requirements.txt
```

---

## Desktop app (optional)

If you prefer a wizard instead of typing commands, use the desktop app. See [`gui/README.md`](gui/README.md). It runs the **same** scripts and produces the **same** CSV files. For **ConnectWise**, pick your **cloud region** from a dropdown or **Custom address** (with a clear warning if you self-host). Default lookback is **365 days** (one year), matching Thread’s web report tool.

---

## Command-line quick start

Follow the **API setup walkthrough** in your PSA’s README (linked in the table above). Then:

**Windows** — from the PSA folder (e.g. `connectwise`):

```text
python cw_ticket_report.py
```

**macOS**

```text
python3 cw_ticket_report.py
```

Use the matching script name: `autotask_ticket_report.py` or `halo_ticket_report.py`.

The script will prompt for credentials unless you set **environment variables** (each PSA README lists the names).

### Common options (all connectors)

| Option | What it does |
|--------|----------------|
| `--days 365` | How far back to count tickets (default **365**) |
| `--msp-name "Acme MSP"` | Your company name in the report title |
| `--exclude-boards "Alerts,42"` | Skip tickets on those boards/queues/teams (names and/or numeric IDs) |
| `--list-boards` | Print boards/queues/teams and IDs, then exit |
| `--exclude-children` | Do not count child/problem tickets |
| `--exclude-sources "4,7"` | Skip tickets from those source IDs (use `--list-sources` first) |
| `--list-sources` | Print ticket source IDs, then exit |

**Example — 90 days, exclude one board by name**

**Windows**

```text
python cw_ticket_report.py --days 90 --msp-name "Acme MSP" --exclude-boards "Automated Alerts"
```

**macOS**

```text
python3 cw_ticket_report.py --days 90 --msp-name "Acme MSP" --exclude-boards "Automated Alerts"
```

### ConnectWise Client ID

ConnectWise requires a **Client ID** for API calls. Thread supplies a default built into the script. If Thread asks you to use a different one, set the environment variable **`CW_CLIENT_ID`** before running (your Thread contact will tell you when this is needed). You do not register your own unless Thread instructs you to.

---

## PSA setup summaries (read-only API users)

Detailed step-by-step instructions with checkpoints are in each PSA’s README. Below is the permission **checklist** only.

### ConnectWise Manage

- **Role:** `Thread Ticket Report (RO)` — Companies → Company Maintenance **Inquire = All**; Service Desk → Service Tickets **Inquire = All**; System → Table Setup **Inquire = All**, Customize → allow only **Service / Service Board**; everything else **None**.  
- **API member:** System → Members → **API Members** tab → new member → API Keys → copy **Public** and **Private** keys (private key shown once).  
- **You will need:** Site URL (cloud region or custom self-hosted `https://` address), Company ID, Public Key, Private Key.

### Autotask

- Copy security level **API User (system) (API-only)** to **Thread Ticket Report - Read Only**; set **No Permission** on all sections first, then **Tickets View = All**, **CRM → Customer & Cancelation = All**, **Web Services API → Can login** checked, **Resource Impersonation** off.  
- **New API User** (from the **New** dropdown — not a normal user).  
- **You will need:** Username (Key), Secret, API Integration Code.

### HaloPSA

- API-only **Agent** + custom **Role** (Tickets and Customers **Read Only**, view other agents’ tickets **Yes**, **Allow use of all Customers**, assign **one** Team or Department).  
- API application: **read.tickets** and **read.customers** only.  
- **You will need:** `https://yourcompany.halopsa.com`, Client ID, Client Secret.

---

## What the CSV looks like

**Shareable report** (`thread_ticket_report.csv`):

```text
Your MSP — Thread ticket report, trailing 365 days
Generated 2026-12-29
PSA: ConnectWise Manage
Monthly window: 2025-12-29T… to 2026-12-29T…

Customer (anonymized),Ticket Count,2025-12,2026-01,…
Customer 001,218,12,45,…
```

**Local mapping** (do not send):

```text
LOCAL ONLY — do not share. Maps anonymized labels back to real customer names.
…
Customer (anonymized),Real Customer Name,Ticket Count
Customer 001,Initech,218
```

Send **`thread_ticket_report.csv`** to your Thread rep (email or whatever channel they gave you). Keep the mapping file for your records if you need to look up who “Customer 001” was.

---

## Troubleshooting

| Problem | What to try |
|---------|-------------|
| `'python' is not recognized` / `command not found` | Install Python; on Windows enable **Add to PATH**; use `python3` on macOS if `python` fails |
| `No module named requests` | Run `pip install -r requirements.txt` from the repo root |
| **401 / 403** from PSA | Re-copy keys with no extra spaces; confirm the API user is read-only but has ticket + company access per the checklist |
| ConnectWise **invalid site URL** | Must be `https://` with no path (e.g. not `…/v4_6_release`). In the **desktop app**, pick your cloud region or **Custom address**. For custom/self-hosted, read the yellow warning — keys go only to the address you enter |
| Halo **URL rejected** | URL must be `https://something.halopsa.com` with nothing after the hostname |
| **Board list empty** (Halo) | Assign at least one Team or Department to the agent role |
| **Board list 403** (ConnectWise) | Table Setup → Customize → allow **Service / Service Board** |
| Report **stopped after 3,000 pages** | Shorten `--days` or exclude more boards/queues; contact Thread if you still need a full pull |
| Autotask company shows as `Customer 12345` | Company name not returned for that ID — check CRM read permission on the API security level |

Error messages are intentionally **generic** (no raw API response bodies) so secrets are not leaked into the terminal or log files.

---

## Security and privacy

- Scripts contact **only your PSA’s HTTPS API**. **ConnectWise:** you choose the address (standard cloud regions or your own self-hosted URL). **Halo:** `*.halopsa.com` only. **Autotask:** your zone from Autotask’s lookup, on `*.autotask.net`.  
- **HTTPS only**; redirects to another host are refused.  
- Autotask **pagination links** are validated so they cannot point at another server.  
- Credentials are read from your keyboard or environment variables — they are **not** written into the CSV files.  
- No data is sent to Thread, Lovable, or any Thread backend by these scripts.

---

## Repository layout

```text
shared/           # Report formatting, monthly columns, secure HTTP helpers
connectwise/      # ConnectWise connector + README
autotask/         # Autotask connector + README
halo/             # HaloPSA connector + README
gui/              # Optional desktop wizard
tests/            # Automated tests (python3 -m unittest discover -s tests)
```

Run tests from the repo root after `pip install -r requirements.txt`:

```text
python3 -m unittest discover -s tests
```

---

## License

See [LICENSE](LICENSE).