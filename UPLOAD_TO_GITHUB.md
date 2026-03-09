# Upload Whole Project to GitHub - One Time

## Problem
Push fails: **Permission denied to Poornima1996** (wrong account for Poornima2026's repo)

---

## Fix: Use Correct GitHub Account (Poornima2026)

### Step 1: Clear cached GitHub credentials (Windows)

1. Press **Win + R**, type `control` and press Enter
2. Go to **User Accounts** → **Credential Manager** → **Windows Credentials**
3. Find **git:https://github.com** and click it
4. Click **Remove**

### Step 2: Push (will prompt for login)

Open **Command Prompt** or **PowerShell** in project folder:

```cmd
cd "C:\Updated Dashboard"
git push origin main --force
```

When prompted:
- **Username:** Poornima2026
- **Password:** Use a **Personal Access Token** (not your GitHub password)

---

## Create Personal Access Token (if needed)

1. Go to https://github.com/settings/tokens
2. Sign in as **Poornima2026**
3. Click **Generate new token (classic)**
4. Name: `Dashboard-upload`
5. Expiration: 90 days (or No expiration)
6. Check: **repo** (full control)
7. Click **Generate token**
8. **Copy the token** (you won't see it again)
9. When Git asks for password, **paste the token**

---

## After First Upload

Once the whole project is uploaded:
- **Next updates:** Only push changed files (see GIT_WORKFLOW.md)
- Use: `git add -u` then `git commit` then `git push`
