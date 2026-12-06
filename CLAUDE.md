# CLAUDE.md

Read `docs/brief.md` first, then `local.md` (untracked: this machine's addresses): it is this repo's goal, scope, constraints and the facts so far. The user-level rules apply (open items
at the end of every reply, question IDs, commits as `type(scope): summary`, Gitea only, test-first).

- **The game install belongs to the cp2077 port session** ((its bus address is in `local.md`)): never change the game folder, launch the
  game or touch saves; ask it for load and play tests (`docs/brief.md`, Constraints).
- **Never commit a save file or game files.**
- **Public since 6 Dec 2026:** MIT (D23 (a)), mirrored to GitHub `AlonRR/cp2077-completion-tracker` (D24 (a)). The user
  approved the first push only: each later GitHub push needs their yes, unless they make it standing. The Nexus upload is
  theirs (`docs/nexus-page.md`).
- **A check for machine details names patterns, never the real names**: a test that greps for the user name or host name
  puts them in the repo itself, and the push gate refuses the commit (4 Dec 2026).
