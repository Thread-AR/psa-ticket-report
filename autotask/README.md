# Autotask — ticket report

Use this script when your PSA is **Autotask**. See [`../gui/README.md`](../gui/README.md) for the optional desktop wizard.

## Before you start

You need **Autotask admin** rights under **Admin → Organization Settings & Users**. Allow about **10 minutes**.

## Step-by-step API setup

### 1. Copy and restrict the API security level

1. **Admin** → **Organization Settings & Users** → **Resources/Users (HR)** → **Security Levels**.  
2. Find **API User (system) (API-only)** → context menu → **Copy**.  
3. Name the copy **Thread Ticket Report - Read Only**.  
4. On the copy, click **No Permission** on **all eleven** section headers first.  
5. Then enable only:  
   - **Service Desk → Tickets:** **View = All** (Add/Edit/Delete off)  
   - **CRM → Customer & Cancelation:** **All** (for company names)  
   - **Web Services API → Can login to Web Services API:** checked  
   - **Service Calls:** **Mine** (lowest option — report does not use service calls)  
   - **Resource Impersonation:** off  
6. **Save**.

**Checkpoint:** Reopen the level — Tickets View = All, Customer & Cancelation = All, impersonation off, API login checked.

### 2. Create an API user

1. **Resources/Users** → **New** dropdown arrow → **New API User** (not “New User”).  
2. Name e.g. **Thread Ticket Report (Read-Only)**; use an email on **your** domain.  
3. **Security Level** = **Thread Ticket Report - Read Only**.  
4. **Generate Key** (username) and **Generate Secret** — copy both immediately.  
5. **API Tracking Identifier:** **Custom (Internal Integration)**, name **Thread Ticket Report** → **Save** → copy the **Integration Code**.

**Checkpoint:** Username, Secret, and Integration Code written down.

## Run the script

**macOS**

```bash
cd autotask
python3 autotask_ticket_report.py --msp-name "Your MSP Name"
```

**Windows**

```text
cd autotask
python autotask_ticket_report.py --msp-name "Your MSP Name"
```

### Useful flags

Same as other PSAs: `--days`, `--exclude-boards` (queues), `--list-boards`, `--exclude-children`, `--exclude-sources`, `--list-sources`.

### Environment variables

- `AUTOTASK_USERNAME`, `AUTOTASK_SECRET`, `AUTOTASK_INTEGRATION_CODE`

## Output

See main [README](../README.md). The script resolves your Autotask **zone** automatically from your username.

## If something goes wrong

- **No “New API User”:** Your login cannot create API users.  
- **Company names missing** (`Customer 12345`): CRM read access too tight — check step 1.  
- **401 on zone lookup:** Username wrong or API login unchecked.