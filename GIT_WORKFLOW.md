# Git Version Control - Best Practices

## Repository
- **Remote:** https://github.com/Poornima2026/Dashboard-and-Packing-list.git
- **Branch:** main

---

## Workflow: Local → Git → Production

### 1. Make changes locally
Edit your code in `C:\Updated Dashboard`

### 2. Check what changed (only updated files)
```bash
git status
```
Shows modified, added, deleted files.

### 3. Stage only the files you want to push
```bash
# Stage specific files
git add Backend/Packing/services/ctn_allocation_service.py
git add Frontend/src/config/api.js

# Or stage all changed files
git add -u

# Or stage everything (new + modified)
git add .
```

### 4. Commit with a clear message
```bash
git commit -m "Fix: CTN allocation - same-as set batch ordering"
```

### 5. Push to GitHub (only your commits go up)
```bash
git push origin main
```

### 6. Update production
On the production server:
```bash
cd /path/to/production
git pull origin main
# Restart services if needed
```

---

## First-Time Setup (if needed)

### Link to existing GitHub repo
```bash
cd "C:\Updated Dashboard"
git remote add origin https://github.com/Poornima2026/Dashboard-and-Packing-list.git
```

### First push (if local is ahead)
```bash
git add .
git commit -m "Initial commit - Dashboard and Packing List"
git branch -M main
git push -u origin main
```

### If GitHub has different history - merge first
```bash
git pull origin main --allow-unrelated-histories
# Resolve any conflicts in editor, then:
git add .
git commit -m "Merge remote main"
git push origin main
```

### If you want to replace GitHub with your local (use carefully)
```bash
git push origin main --force
# WARNING: This overwrites GitHub. Only use if GitHub has old/wrong content.
```

---

## Best Practices

| Do | Don't |
|----|-------|
| Commit small, logical changes | Commit huge batches |
| Write clear commit messages | Use vague messages like "fix" |
| Pull before push | Push without pulling |
| Use `.gitignore` for secrets | Commit `.env` or passwords |
| Stage only what you need | `git add .` without reviewing |

---

## Files Never Committed (in .gitignore)
- `.env` (secrets)
- `node_modules/`
- `__pycache__/`
- `Frontend/build/`
- `logs/`

## Files Always Committed
- Source code (`.py`, `.js`, `.jsx`)
- `.env.example` (template without secrets)
- `.gitignore`
- Config templates
