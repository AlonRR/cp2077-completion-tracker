# Probe run 1: what the journal lists on real saves (4 Dec 2026)

The `journal_dump` probe (commit fb4eed6) was load-tested by the port session on two of its saves, game 2.5 with Phantom
Liberty: an early save (end of the prologue) and a late one (52.8 h, level 41). Both ran clean: done marker "ok", no CET
error, no crash. Raw files stay in the gitignored `out/probe-runs/`; only the counts below are recorded.

## Measured

| | early save | late save |
|---|---|---|
| quests listed (all four filter bits) | 17 | 105 |
| state Inactive | 1 | 2 |
| state Active | 6 | 20 |
| state Succeeded | 10 | 83 |
| state Failed | 0 | 0 |

- **`GetQuests` does not list undiscovered quests.** The inactive filter returns 1-2 entries (one is a generic
  street-story container), so the journal on a save holds only quests the player has met. A full denominator does not
  come from `GetQuests`.
- **The journal path, not the quest type, tells the categories apart.** On the late save:
  - `quests/street_stories/<district>/sts_*` are typed `StreetStory`: these are the **gigs**.
  - `quests/minor_activities/<district>` are typed `Contract`, one entry per district: these look like the **NCPD
    scanner hustle** containers, so a hustle is probably a child objective of a district entry, not a quest of its own.
  - `quests/minor_quest/ma_*` are typed `CyberPsycho`: cyberpsycho sightings.
  - `quests/side_quest/*` are `SideQuest`, `quests/minor_quest/mq*` are `MinorQuest`, `quests/main_quest/*` are
    `MainQuest`; one side-quest path (`sq032`) is typed `MainQuest`, and `quests/meta/*` entries exist with both types.
  - Phantom Liberty entries have paths starting `ep1/`, and `IsEp1Entry(entry)` returns true for them.
- **`GetTitle` worked but the localisation call did not:** `GetLocalizedTextByKey` wants a CName, so the title column is
  empty on all 122 rows. Every other column read without error.

This corrects the type-to-category table in `journal-api.md` (it mapped gigs to `Contract` and hustles to `StreetStory`).

## Next check

Whether the journal tree itself (folder entries and their children, `GetChildren` with every filter bit) holds the quests
not yet met, and what the children of an NCPD district entry and of a gig look like (phases, objectives, their states).
