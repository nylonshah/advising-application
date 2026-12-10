# Local advising demo

## Start and stop

From this repository, run:

```sh
python3 scripts/run_local_demo.py --port 8006
```

If Metal cannot initialize in your execution environment, use the tested CPU path:

```sh
python3 scripts/run_local_demo.py --cpu --port 8006
```

Open http://127.0.0.1:8006. Ctrl+C stops both processes. If the app is already running, stop that process before starting a second copy. Do not run multiple model servers on port 8081.

To create the synthetic demo account on a fresh checkout, run `python3 -m scripts.seed_demo_account` once. It does not reset an existing account. It also adds a labeled fictional 12-credit plan if that fixture is absent; existing history, profiles and plans are preserved. The read-only sample workspace includes the same illustrative plan. The initial account is:

- Email: `demo@pathway.invalid`
- Password: `Pathway-demo-2026!`
- Seven initial synthetic CS records, including an in-progress course; later edits remain saved.

This is a local test account, not a university account. You may also register a new local account. Local and hosted accounts are separate. Login sessions, course history, conversations and saved plans persist in `instance/advising.sqlite3` after server restarts. Do not delete that file. The launcher explicitly selects this database and does not connect to Render. Back it up only while the app is stopped, or use SQLite's backup API. Passwords are hashed; the database has owner-only permissions.

## Demo sequence

1. Sign in. Explain the sample courses in My courses and the existing CSV import/review feature. PDF extraction is not implemented.
2. Open Ask Pathway, ask: “Help me plan Spring 2027 with 12 to 15 credits based on my course history and remaining CS Data Science requirements. Prepare a draft I can save, and keep your explanation brief.”
3. Point to the official source links and unresolved checks. A proposal does not save itself.
4. Ask for a lower credit load or another option. Review and apply the revised proposal.
5. Open My plan, reload, sign out/in, and reopen it. The plan remains saved.
6. Open Stellic yourself to verify the official audit, offerings and enrollment permissions.

CPU inference was measured at roughly 108 seconds for an initial multi-tool planning conversation before adding the larger bulletin context. The browser test with bulletin retrieval took about 195 seconds on CPU. Response times vary with retrieval and tool calls. Metal acceleration is the preferred startup path on an unrestricted M3 Pro terminal, but could not be verified from the restricted agent environment. Allow a warm-up question before presenting. Existing saved results are available immediately; they are clearly persisted conversations, not simulated live replies.

## What is included

- Qwen3-4B Q4_K_M from the publisher's Hugging Face repository (approximately 2.5 GB).
- Official llama.cpp macOS arm64 runtime b12977, downloaded into the ignored `instance/runtime` directory.
- Local OpenAI-compatible endpoint on loopback port 8081; no hosted model fallback.
- 234 official bulletin documents / 966 searchable passages across 2024–25, 2025–26 and 2026–27; 587 extracted fixed-credit undergraduate Luddy course records before deduplication against the existing catalog.
- Existing Kelley primary majors and O'Neill programs, with shared GenEd.
- Additional Luddy CS, standalone Data Science, Informatics, Intelligent Systems Engineering and the published 2026–27 Computer Engineering pathway. These additional profiles are **retrieval-only**, not complete encoded audits.
- Source-linked recommendations and account-scoped, revision-checked plan proposals.

The importer crawls reachable Luddy undergraduate degree and course pages, plus the existing Kelley/O'Neill source inventory. It does not claim to mirror every IU publication or linked external site. Variable-credit courses and special topics may need manual review. Official term offerings and seats are not imported.

## Rebuild source passages

```sh
python3 scripts/build_bulletin_corpus.py
```

Install `requirements-ingest.txt` first. This developer script uses beautifulsoup4; normal application runtime uses the standard library. Cached source HTML stays in ignored `data/staging/chat`; the searchable public corpus is `data/bulletin_corpus.json.gz`. The script records failures and never sends student data to IU.

## Reproduce model/runtime installation

Download `Qwen3-4B-Q4_K_M.gguf` from https://huggingface.co/Qwen/Qwen3-4B-GGUF into `instance/models/`.
Download `llama-b12977-bin-macos-arm64.tar.gz` from the official https://github.com/ggml-org/llama.cpp/releases/tag/b12977 release and extract under `instance/runtime/`.

Never commit student databases, model weights, local runtime binaries or API keys.
