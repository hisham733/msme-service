# PMG “no images” — the body-image stage was switched off, not broken

*Reply 2026-11-26 (S20), message 12. One setting changed; no code change.*

## 1. Why it said no images

The PMG run at 02:03 took the `WEB_FETCH_MODE=off` branch. That gate (`D28`) skips **all three** image
stages together:

| Stage | Status in the old run | Why |
|---|---|---|
| `body_images` | **skipped** | `WEB_FETCH_MODE=off` |
| `web_fetch` | skipped | same |
| `asset_link` | skipped | same |

The email text was read (`article`, subject 98), but nothing in the body/HTML was fetched, so
`hasPic=false` and the row was “not ready”. Nothing was wrong with the image detector — it never ran.

⭐ Decision — §1: nothing to decide.

## 2. What was changed

`data/settings.json`: **`WEB_FETCH_MODE` `off` → `probe`** (the value the compose file already declares).
It applies to the next run — no restart, no code change.

Re-ran the same email (`f4e493c8`, checklist row **435**):

| Stage | Result |
|---|---|
| `body_images` | **found 2, photos** `bodyphoto-1.jpg`, `bodyphoto-2.jpg`; 0 skipped |
| `web_fetch` | probe: 2 links tried; the PMG release page returned **4 images** |
| `collect` | 1 candidate — the release page, 6,488 chars |
| `verify` | article true, **`hasPic=true`**, score 98, ready |
| `archive` | **6 images** (`bodyphoto-1/2.jpg` + `webphoto-1/2/3/4`), 0 originals |
| `filter` | **EDITOR REVIEW 63** (not ACCEPT) |

Old row **426** stays as the honest “off” result; row **435** is the current one.

⭐ Decision — §2: nothing to decide.

## 3. The rule to remember

Body images are coupled to `WEB_FETCH_MODE`:

- `off` → no body images, no web pages, no asset links (fastest, but “no images” is expected);
- `known` → only known publisher pages, body images on;
- `probe` → tries promising links, body images on. **This is now the setting.**

If you ever see “no images” again, check the `body_images` stage first: a `skipped` status means the
mode, not the email.

⭐ Decision — §3: nothing to decide.

## 4. Side effects

- The setting affects **all future runs** (web fetching + images). It matches `docker-compose.yml`
  (`WEB_FETCH_MODE=probe`), so this restores the intended behaviour.
- Replies and auto-repurpose were suppressed for the re-run; the result is EDITOR REVIEW, so nothing was
  exported.
- No code, test or container rebuild was needed; only `data/settings.json`, `NOW.md` and this reply.

⭐ Decision — §4: keep `probe` on (recommended) or put it back to `off`? Not blocking.

## Recap

| Item | State |
|---|---|
| `WEB_FETCH_MODE` | `off` → **`probe`** (settings, persisted) |
| PMG re-run | row **435**, 2 body + 4 web images, ready 98, EDITOR REVIEW 63 |
| Archive | `all_emails/PMG …_1/` — article `.md` + 6 images |
| Tests / build | untouched (no code change) |
| `NOW.md` | records the mode and the re-run |

## What I recommend next

Leave `probe` on and, if you want the earlier “off” emails corrected, re-run them the same way. Nothing
else is waiting from this report.
