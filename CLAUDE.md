## Agent skills

### Issue tracker

Issues and specs live as GitHub Issues on `Ditmanson/caninecommunication`. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context layout (`CONTEXT.md` + `docs/adr/` at the repo root). See `docs/agents/domain.md`.

## Project

Business/booking site of K9-Communication LLC — the professional, conversion-focused counterpart to its casual blog at griz.sh (`../k9-blog`). See `CONTEXT.md` for the domain glossary. Griz and Denali's training records were copied from the old griz.sh into `/training-records/` (Nov 2026). The old site was replaced by the blog on 2026-11-22, with no redirects.

## Workflow

- Solo dev (owner + Claude). Iterative design, test-driven development.
- Stack (ADR 0001): Hugo + Bulma (npm/Hugo Pipes) + htmx + Alpine.js. AWS-native, same AWS account as griz.sh.
- **The site is live** at k9-communication.com on Amplify, which auto-builds `main`. A push is a deploy: commit freely, but push only when the owner says so.
- **Test before committing:** `python3 -m unittest discover tests` (builds the site; checks home page structure and every internal link/anchor), plus `hugo server` on localhost for visual checks, including phone width (~390px).
- **Lambdas are live:** `chat-agent` (the Cross-site agent: reads this site's and the blog's `index.json`) and `client-capture` (deployed, currently unused). Updating code with `lambda/<name>/deploy.sh` is reversible and fine once the owner has approved the change. Creating new AWS resources still needs explicit owner confirmation first.
- **Keep the chat agent in sync:** `BUSINESS_FACTS` in `lambda/chat-agent/handler.py` repeats prices, policies, booking paths, and contact info. When those change on the site, update it and redeploy.
- **Still off:** Stripe (`paymentsLive: false`, see #7) and the Turnstile CAPTCHA (needs owner-created Cloudflare keys). Don't enable either without the owner.

## Page colors

Like the home page: every page's first section is pine (CSS: `main > section:first-child`), then each `##` section of the content takes a turn, black then pine (`_partials/bandedContent.html`, in place of `.Content`). Group class pages band at `###` too, from the class plan on. Buttons and links on dark bands are gold.

## Group classes

`/group-classes/` lists only upcoming classes, soonest first; `/group-classes/archive/` lists past ones. Nothing is moved by hand: `_partials/classList.html` splits at the end of the class day (Mountain time) at build, and a small script re-checks in the browser, so the split stays right between deploys. Class URLs never change. New plans: the `group-lesson` skill.

A class's `attending: [griz, denali, donar]` (training-records slugs) puts it on each dog's record page as a "Group class" row, once the class day is over (same build + browser check). Griz and Denali are at every class; add client dogs when the owner says who came.

## New content inbox

`newcontent.md` (repo root, untracked) is the owner's scratch inbox for new material (notes, video links, rough copy). When told to "review the new content":

1. Read `newcontent.md`; if unclear, ask (grill) before building.
2. Make the edits: new/updated pages, training records (`new-training-record` skill), FAQ, `BUSINESS_FACTS` sync if facts changed, etc.
3. Run the tests and check the build.
4. When the owner says we're done, reset the inbox with `echo > newcontent.md`. Never reset before then.

Commit/push/tag still follow the usual rules (only when the owner says so).

## Versioning

Annotated git tags, `vMAJOR.MINOR.PATCH`, starting at `v1.0.0` (first complete live site). Tag only when the owner asks.

- **MAJOR**: a redesign or a change in how the business works (e.g. new booking or payment model).
- **MINOR**: new pages, services, FAQ batches, or features.
- **PATCH**: fixes and copy edits.

`git tag -a vX.Y.Z -m "summary"` then `git push origin vX.Y.Z`.
