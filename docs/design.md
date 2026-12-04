# Design: open decisions

The design is settled with the user before any code (`docs/brief.md`, Constraints). Each decision has an ID; the answer is
recorded here with its date.

| ID | Decision | Recommendation | Answer |
|----|----------|----------------|--------|
| D1 | Which journal kinds count toward 100% | every quest kind the journal lists (main, side, gigs, NCPD hustles, cyberpsychos, vehicle and apartment offers) | open |
| D2 | Phantom Liberty | counted when the DLC is installed, also shown as its own line | open |
| D3 | Failed or missed jobs | count as resolved (cannot be redone), shown as a separate "failed" figure | open |
| D4 | Where it shows in game | the journal screen header, plus a CET window for the full table (review board) | open |
| D5 | Framework | CET Lua only: counting, a journal-menu hook that adds a text widget, Native Settings UI entry | open |

## Facts the answers rest on

The journal API research (which entries exist, whether undiscovered quests can be listed for a full denominator) goes into
`docs/research/journal-api.md`.
