# SecondShelf: from pipeline to a brain that runs itself

Vision (from `Docs/PS.md`): capture anything, it files and links itself, you watch it think, you ask it anything, at a public URL.
Supersedes `Docs/implementation-plan.md`, which stays as history. Each phase ends with something you can demo.

## Finish the promise
**Phase 1: Trust the pipeline**
- Read text and PDF files; retry failed classifications; drop stale links on re-link. Done when 15+ real notes are filed correctly.

**Phase 2: One app**
- Graph and Ask tabs, sidebar capture that runs the whole chain, PARA filters. Done when you never need the terminal.

**Phase 3: Public URL**
- Deploy to Streamlit Cloud with a separate demo set of notes, so private ones stay private.
- Public visitors get no capture box, and Ask is rate-limited to protect your Groq quota.

## Make it feel alive
**Phase 4: Capture from anywhere**
- Hosted database first (cloud disks get wiped), then a Telegram bot, then a browser button.

**Phase 5: Answers you believe**
- Chunked notes, a "I don't know" cutoff, clickable citations that light up nodes, 20 test questions.

## Moonshots (each starts small)
**Phase 6: It talks first**
- Weekly digest of forgotten and newly connected notes. First step: one script listing last week's new links.

**Phase 7: It thinks while you sleep**
- Spots clusters, writes summary pages, flags contradictions. First step: summarise the largest cluster.

**Phase 8: It acts for you**
- Turns Projects notes into next actions and calendar drafts you approve. First step: a to-do list from one project.

**Phase 9: A brain for everyone**
- Logins, private per-user brains, voice and phone app. First step: two users who cannot see each other's notes.

## Order of play
- Phases 1–3 are the real product; aim to ship them before touching 4.
- Start a moonshot only after you have used the previous phase for a week.
