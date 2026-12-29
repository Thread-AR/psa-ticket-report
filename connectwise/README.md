# ConnectWise Manage — ticket report

Use this script when your PSA is **ConnectWise Manage**. Prefer a wizard? See [`../gui/README.md`](../gui/README.md).

## Before you start

You need **ConnectWise admin** access (or someone who has it) to create a **Security Role** and an **API Member**. Allow about **8 minutes**.

Nothing in ConnectWise is modified by this tool — the API user can only **read** tickets and companies.

## Step-by-step API setup

Work in ConnectWise Manage in a browser. After each step, use the **checkpoint** to confirm you are in the right place.

### 1. Create a read-only security role

1. **System** → **Security Roles** → **+**.  
2. **Role ID:** `Thread Ticket Report (RO)` → **Save**. (ConnectWise limits role names to ~30 characters — use this exact text.)

**Checkpoint:** You see a long list of permission modules (Companies, Service Desk, System, …).

### 2. Set permissions (read only)

1. **Companies** → **Company Maintenance:** **Inquire = All**, Add/Edit/Delete = **None**.  
2. **Service Desk** → **Service Tickets:** **Inquire = All**, Add/Edit/Delete = **None**.  
3. **System** → **Table Setup:** **Inquire = All**, Add/Edit/Delete = **None**. (Needed to list service boards.)  
4. All other modules: **None**. → **Save**.

**Checkpoint:** Company Maintenance, Service Tickets, and Table Setup show **Inquire = All**.

### 3. Allow only the Service Board table

1. On **Table Setup**, click **Customize**.  
2. Click **>>** to move everything to **Disallow**.  
3. Find **Service / Service Board** in Disallow, select it, click **<** to move it to **Allow**.  
4. **SAVE**.

**Checkpoint:** **Allow** lists only **Service / Service Board**.

### 4. Create the API member

1. **System** → **Members** → open the **API Members** tab (not regular Members).  
2. **+** → **Member ID** `ThreadTixRpt`, **Member Name** `Thread Ticket Report (RO)`, **Role** = your new role, set Location/BU/Territory to your main ones → **Save**.

**Checkpoint:** Tabs include **API Keys**.

### 5. Generate keys

1. **API Keys** → **+** → Save.  
2. Copy **Public Key** and **Private Key** now — the private key is shown **once**.

### 6. Values to use when running the script

| Value | Where it comes from |
|-------|---------------------|
| **Site URL** | Pick a **cloud region** (`na`, `eu`, `au`, or `za` `.myconnectwise.net`) or your **self-hosted/custom** `https://` address |
| **Company ID** | Short ID on the ConnectWise login screen |
| **Public / Private Key** | From step 5 |
| **Client ID** | Thread supplies this; override with env `CW_CLIENT_ID` only if Thread asks |

## ConnectWise site address (cloud vs custom)

Most MSPs use ConnectWise **cloud** — choose the region that matches your login page:

- `https://na.myconnectwise.net` (North America)  
- `https://eu.myconnectwise.net` (Europe)  
- `https://au.myconnectwise.net` (Australia)  
- `https://za.myconnectwise.net` (South Africa)  

**Self-hosted or a custom web address:** use that full `https://` URL instead. The **desktop app** has a **Custom address** option with a yellow warning: *only use this if ConnectWise is self-hosted or non-standard; double-check the address; your API keys will be sent to whatever address you enter.* The **command-line script** prints the same warning and continues (use `--yes` to hide the warning in automation). Private-network addresses are allowed for ConnectWise so on-prem installs can work from your LAN.

## Run the script

From the repo root, install once: `pip install -r requirements.txt` (see main [README](../README.md)).

**macOS**

```bash
cd connectwise
python3 cw_ticket_report.py --msp-name "Your MSP Name"
```

**Windows**

```text
cd connectwise
python cw_ticket_report.py --msp-name "Your MSP Name"
```

### Useful flags

```text
--days 365                  # default: trailing 365 days
--exclude-boards "Alerts"   # comma-separated board names or IDs
--list-boards                 # print board list and exit
--exclude-children            # skip child tickets
--exclude-sources "3,5"       # see --list-sources
--list-sources
--yes                     # skip the custom-site warning (CLI only)
```

When prompted for site address, enter a list number, paste a cloud URL, or choose custom.

### Environment variables (optional)

Set these to skip prompts:

- `CW_COMPANY_ID`, `CW_PUBLIC_KEY`, `CW_PRIVATE_KEY`, `CW_SITE_URL`, `CW_CLIENT_ID`

## Output

Two files in the current folder — see the main [README](../README.md).

## If something goes wrong

- **403 loading boards:** Repeat step 3 (Service / Service Board in Allow).  
- **No API Members tab:** Your login lacks System → Members rights.  
- **Invalid site URL:** Must start with `https://` and be only the host (no `/v4_6_release` path).  
- **401:** Wrong Company ID or key pair.