# CLAUDE.md

Read `docs/brief.md` first, then `local.md` (untracked: this machine's addresses): it is this repo's goal, scope, constraints and the facts so far. The user-level rules apply (open items
at the end of every reply, question IDs, commits as `type(scope): summary`, Gitea only, test-first).

- **The game install belongs to the cp2077 port session** ((its bus address is in `local.md`)): never change the game folder, launch the
  game or touch saves; ask it for load and play tests (`docs/brief.md`, Constraints).
- **Never commit a save file or game files.**
- **Public since 6 Dec 2026:** MIT (D23 (a)), mirrored to GitHub `AlonRR/cp2077-completion-tracker` (D24 (a)). Standing
  approval since 6 Dec 2026 (A28): push `main` to GitHub after each Gitea push, fast-forward only, never force, secret
  gate on; tags and other branches still need the user's yes. The Nexus upload is
  theirs (`docs/nexus-page.md`).
- **No release ships a known defect** (D47 (a), 13 Dec 2026: "we Don't ship broken code as a policy"): a fault seen
  before an upload (in a load test or a release screenshot) is fixed, covered by a test where one can catch it, and load
  tested, then released; if the faulty commit was already tagged, the fix ships under the next version and the tag stays
  (git tags are never moved). Release shots are viewed at full size before any upload.
- **A check for machine details names patterns, never the real names**: a test that greps for the user name or host name
  puts them in the repo itself, and the push gate refuses the commit (4 Dec 2026).
