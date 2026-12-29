# HaloPSA — ticket report

Use this script when your PSA is **HaloPSA**. See [`../gui/README.md`](../gui/README.md) for the optional desktop wizard.

## Before you start

You need **Configuration** and **Teams & Agents** admin rights in Halo. Allow about **8 minutes**.

## Step-by-step API setup

### 1. Create an API-only agent

1. **Configuration** (gear) → **Teams & Agents** → **Agents** → **New**.  
2. Name: **Thread Ticket Report Agent (Read-Only)**.  
3. Check **API-only agent** → **Save**.

**Checkpoint:** Agent appears with API-only checked.

### 2. Create and assign a read-only role

1. **Configuration** → **Teams & Agents** → **Roles** → **New** (dedicated role — do not reuse Admin).  
2. **Permissions:** Ticket access **Read Only**, Customers **Read Only**, **Can view Tickets assigned to other Agents** = Yes, **Allow use of all Customers** = Yes, **Membership level to all Departments** = View all.  
3. Under **Departments & Teams**, assign **exactly one** Team **or** one Department (required for `--list-boards` to return teams).  
4. Save role → assign it to your API-only agent → **Save**.

**Checkpoint:** Agent has one team/dept and Read Only on tickets/customers.

### 3. Register an API application

1. **Configuration** → **Integrations** → **Halo API** → **View Applications** → **New**.  
2. **Application Name:** `Thread Ticket Report (Read-Only)`  
3. **Authentication:** Client ID and Secret (Services), **Agent** = your API-only agent.  
4. **Permissions** tab: enable only **read.tickets** and **read.customers** → **Save**.  
5. Copy **Client ID** and **Client Secret**.

**Checkpoint:** Only those two scopes are enabled.

### 4. Values for the script

| Value | Example |
|-------|---------|
| **Site URL** | `https://yourcompany.halopsa.com` (no `/api` or trailing path) |
| **Client ID / Secret** | From step 3 |
| **Tenant** | Only some multi-tenant hosts — leave blank if unsure (`HALO_TENANT`) |

## Run the script

**macOS**

```bash
cd halo
python3 halo_ticket_report.py --msp-name "Your MSP Name"
```

**Windows**

```text
cd halo
python halo_ticket_report.py --msp-name "Your MSP Name"
```

### Useful flags

`--days`, `--exclude-boards` (teams), `--list-boards`, `--exclude-children`, `--exclude-sources`, `--list-sources`.

### Environment variables

- `HALO_BASE_URL`, `HALO_CLIENT_ID`, `HALO_CLIENT_SECRET`, optional `HALO_TENANT`, `HALO_SCOPE`

## Output

See main [README](../README.md).

## If something goes wrong

- **Empty team list:** Assign at least one Team or Department to the role (step 2).  
- **401 on token:** Check application permissions **and** agent role — both layers are required.  
- **URL rejected:** Must be `https://….halopsa.com` only.