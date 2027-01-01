# Nexus page draft

A draft of the mod's Nexus Mods page, to paste when the user publishes it (`docs/brief.md`, In scope). Nexus pages take
BBCode; the headings below map to `[size=4][b]...[/b][/size]` and the lists to `[list][*]...[/list]`. Nothing here is
published by this repo.

## Fields

- **Name:** Completion Tracker
- **Category:** User Interface (alternative: Gameplay)
- **Version:** 1.3.0 (the plugin reports 1.3.0 to RED4ext)
- **Game version:** 2.51 (1.3.0); 2.5 (1.1.4, kept as a second main file, D65 (a))
- **Requirements are file to file since 27 Dec 2026** (port session): each uploaded file has its own list, a new upload starts with an
  empty one, and it has no "optional" mark. Set it after every upload with the port repo's `scripts/nexus-author.py require`.
- **Requirements (Nexus "Requirements" tab):** Cyber Engine Tweaks, redscript, RED4ext, Codeware, RedFileSystem, RedData;
  Native Settings UI as optional.
- **Permissions:** MIT (D23 (a), 6 Dec 2026): open permissions, modpacks and collections allowed, credit by keeping the
  notice. The RED4ext plugin's folder carries the RED4ext.SDK MIT notice.
- **Source:** the public GitHub repository (D24 (a), 6 Dec 2026), `AlonRR/cp2077-completion-tracker`.
- **Images:** screenshots of the journal Completion tab and of the Load Game panel, 1920x1080, on saves whose visible
  thumbnails are clean (1.1.1 replaces the three 1.0.0 images, which show the old look).
- **LLM disclosure:** Nexus asks about AI-generated content on upload; the honest answer is that the code and text were
  drafted with an LLM agent and reviewed and tested by the author.

## Summary (the one-line field)

See how much of Night City you have finished: a completion percentage with a breakdown by category, in the journal and on
the Load Game screen.

## Description

**Completion Tracker** shows how much of Cyberpunk 2077 you have completed, as a percentage, with a breakdown by category.

**Where it shows**

- In the journal: a Completion tab after the quest filters, showing the overall percentage. Select it and the list shows
  one row per category (Main, Side, Gigs, NCPD, Cyberpsychos, Phantom Liberty, Other); pick a category to see its missions,
  and a mission to open its journal page.
- On the Load Game screen: "Completion" and the percentage in the info line of every save the mod has counted, and a
  framed panel with the full breakdown for the selected save, so you can compare saves without loading them.
- Both use the game's own widgets and theme colours, so they look like part of the interface.

**New in 1.3.0**

- Pick a category in the journal's Completion tab and its missions are listed: open ones on top, finished ones under them, and
  how many you haven't found yet. Pick a mission to open its journal page, where you can track an open mission or show it on the map.
- Main is now out of 28 instead of 41, so your percentage will change. The three life-path openings count as one mission, and
  so do the 12 ending missions: done once you have finished any ending.
- Saves recorded by an older version are counted again when you select them on the Load Game screen. Until then their row shows no
  percentage. The same happens after you change a count setting.
- A save you have selected once keeps its percentage in the list, also after a restart.
- On the Load Game screen, the panel shows a loading icon while it reads a save, and asks you to select one when none is.
- New setting: "Count each ending separately" counts all 12 ending missions, and remembers each one the mod sees finished. It is
  off by default.
- Saves made during an ending or after the credits now get their own figures.
- The new lists work with a controller's buttons. The sticks haven't been tested.

**New in 1.2.2**

- In the journal's Completion tab, a clicked category now stays selected. Before, it showed only while the mouse was over it.

**New in 1.2.1**

- The RED4ext plugin is back for game version 2.51: saves made before you installed the mod show their figures on the
  Load Game screen again.
- On the Load Game screen, a lifepath heading or the Cross Progression button now empties the panel instead of leaving
  the last save's figures.
- Changing the vehicle offers setting now updates the Load Game screen's figures too.

**New in 1.2.0**

- Works on game version 2.51. Still on 2.5? Use 1.1.4 from the Files tab.
- 1.2.0 did not include the RED4ext plugin yet; it returned in 1.2.1.
- On the Load Game screen, a message such as "No completion figures for this save" now wraps inside the panel
  instead of running past its edge at some resolutions. 1.1.4 brings the same fix to game 2.5.

**New in 1.1.3**

- The journal tab's percentage no longer runs under its tick icon: the tab is a little wider and the figure starts after
  the icon.
- A support report script: if the mod doesn't work for you, it writes one file to paste into a post (see "If it doesn't
  work" below).
- 1.1.2 had the same changes but was never downloadable: Nexus's file check held it because the script was inside the
  mod's zip. The mod and the script are now separate files.

**New in 1.1.1**

- The journal line became a Completion tab with one row per category, browsable by mouse, keyboard or pad.
- The Load Game percentage moved into each save's info line, and the breakdown into a framed panel like the game's own.
- Opening the journal within the first 30 seconds of play now counts at once (menus pause game time, so the count could
  wait until you left the menu and played on).

**What counts**

- Every quest the journal lists: main jobs, side jobs, gigs, NCPD scanner hustles, cyberpsychos, apartment offers and the
  rest.
- NCPD counts the 46 hustles that have a journal entry, such as "Reported Crime: ...". "Assault in Progress" markers have
  none, so they aren't counted.
- The opening mission counts once, whichever life path you chose. The ending missions count as one, unless you turn on "Count
  each ending separately".
- Failed or missed jobs count as done (they cannot be redone); the panel shows how many failed.
- Phantom Liberty counts when you have it, on its own line. You can leave it out of the total.
- Vehicle offers are left out by default (the game never marks them complete, even with every car bought); a setting
  counts them.
- Quests added by other mods are shown on their own Mods line and left out of the total by default; a setting counts them.

**Old saves**

Every save made with the mod installed carries its figures. Saves made before you installed it are read by the included
RED4ext plugin when you select them on the Load Game screen: read only, in well under a second, and nothing is written to
your saves. Without the plugin (for example when RED4ext skips it after a game patch) those saves show no percentage
until loaded and saved once, and saves recorded by a version before 1.3.0 keep their old percentage.

**Compatibility**

- 1.3.0 is built and tested on game version 2.51 with Phantom Liberty. It needs RED4ext 1.32.0, Codeware 1.22.1,
  RedFileSystem 0.17.0 and RedData 0.12.0, or newer.
- Not tested in 1.3.0: the new lists on screens wider than 16:9, and playing through an ending with the mod on (it was tested on
  saves from after one).
- If you also use REDmod or mod.io mods, skip RED4ext 1.32.1: it can stop redscript mods like this one from loading.
  RED4ext 1.32.2 fixes that.
- 1.1.4 is for game version 2.5, with RED4ext 1.31.1, Codeware 1.21.6, RedFileSystem 0.16.1 and RedData 0.11.1. Both are
  main files on the Files tab; pick the one for your game version. In 1.1.4 a clicked category in the journal does not stay
  selected; use the up and down keys instead.
- The RED4ext plugin is built for one game version (1.1.4 for game 2.5, 1.3.0 for game 2.51). After a game patch RED4ext skips it until an update is out; the rest of the
  mod keeps working.
- Changes nothing in the game's quests or saves: it only reads the journal and the save files.

**Install**

Install with a mod manager, or extract into the game folder. Uninstall by removing the mod and the folder
`r6/storages/CompletionTracker`.

**If it doesn't work**

Download the report script, `CompletionTracker-report.bat`, from the mod's GitHub repository
(<https://github.com/AlonRR/cp2077-completion-tracker/blob/main/mod/completion_tracker/CompletionTracker-report.bat>, the
"Download raw file" button at the top right of the file) and save it anywhere, your Desktop for example. Double-click it; it is plain text, so you can read it first. It
asks for your game folder: paste the folder's path and press Enter (in Steam: right-click the game, Manage, Browse
local files, then copy the address bar). It reads version numbers and log tails, changes nothing, and writes one file,
`CompletionTracker-report.txt`, on your Desktop. Paste that file into a post or bug report. Your user name, computer name
and profile path are replaced by placeholders.

Doing it by hand, give: the game version (Cyberpunk2077.exe, Properties, Details), the versions of RED4ext, Codeware,
RedFileSystem, RedData, Cyber Engine Tweaks and redscript, and the end of these logs: `red4ext/logs/red4ext-<date>.log`
(the newest), `r6/logs/redscript_rCURRENT.log`, `bin/x64/plugins/cyber_engine_tweaks/cyber_engine_tweaks.log`.

**Settings** (with Native Settings UI): Show in journal, Show on load screen, Count Phantom Liberty in the total, Count
vehicle offers in the total, Count mod quests in the total, Count each ending separately.

## Before publishing

- **Draft made 6 Dec 2026 (T25):** Nexus mod 40732, unpublished. General (this page's text, version 1.0.0, AI tags
  "AI-Generated" for mod content and media with a note), Files (the zip, Main, 1.0.0), Requirements (mod-level, the
  "legacy" mode, so no file versions are pinned; Native Settings UI noted as optional) and Permissions (third-party
  content yes, RED4ext.SDK credited; custom licence text stating MIT) are saved. Media: empty again. Two load-test
  captures were added and then removed the same day: they were 1280x720, and the Load Game list's save thumbnails
  show adult content. The settings-page capture is unusable too (it lists other installed mods).
- **Screenshots wanted** (asked of the port session on the bus, 6 Dec 2026): 1920x1080 PNG, on saves whose visible
  thumbnails are clean; the Load Game panel and the journal line, each twice: with other quest-adding mods enabled (the
  Mods line shows) and with only this mod and its requirements; optionally a clean wide shot to crop to the 1300x372
  header. No mod-menu shots. They land in the untracked `out/nexus-shots/`.
- **What the run showed** (port session, 6 Dec 2026): the Mods line follows the save, not the installed mods. A save
  that holds a mod quest shows "Mods 1/2" on the Load Game panel even with every other mod removed, and the journal
  hides Mods by default (`Format.reds`), so the with-mods and ours-only shots look the same apart from other mods' UI.
  The 2.5-era Nomad saves with mod quests have two thumbnails of V in a low-cut top; the 2.31-era saves have only
  place thumbnails and no Mods line.
- **Uploaded 8 Dec 2026:** `ours-only-journal` and `with-mods-load-game-older-saves` (1920x1080, clean thumbnails). The
  Mods-line shot: the owner chose the cropped copy (D30 (a), 8 Dec 2026), uploaded 9 Dec as the third image; a copy with the thumbnail column cropped off is
  `out/nexus-shots/with-mods-load-game-no-thumbs.png` (1365x1080).
- **Published 10 Dec 2026 (A31):** mod 40732 is live at https://www.nexusmods.com/cyberpunk2077/mods/40732, with
  version 1.0.0, one file and three images. The publish dialog's "credit original authors" step was already covered
  by the RED4ext.SDK credit on Permissions.

- The user's account and the upload are the user's own steps; the zip is `out/completion_tracker_cet.zip` built with
  `uv run python scripts/build_mod.py --plugin` from a tagged commit.
- Check the requirements' current versions against the game patch of the day: RedFileSystem and RedData list RED4ext
  1.31.0 or later and redscript 0.5.32 or later for game 2.5 (their Nexus pages, read 6 Dec 2026).
- **1.1.0 not uploaded (D47 (a), 13 Dec 2026):** tagged `v1.1.0` at aed5aa7 and smoke tested by the port session (run
  ct-native6-A1), but its Load Game shot showed "Phantom Liberty" running into its count, so the fix ships as 1.1.1 and
  1.1.0 never goes to Nexus. Its journal-tab shot also had a graphics-driver overlay on top: release shots are viewed at
  full size before upload.
- **Published 13 Dec 2026 (A45):** 1.1.1 is live on mod 40732: the mod version and this page's description (Where it
  shows, New in 1.1.1) saved; the zip (`CompletionTracker-1.1.1.zip`, sha256 998d8186...8985, built at 564a76b) uploaded
  as an update of the 1.0.0 main file, which was archived, with the "New in 1.1.1" lines as its changelog; the gallery is
  `v111-load-game` (thumbnail), `v111-journal-overview` and `v111-journal-tab`, and the three 1.0.0 images were deleted
  (their files stay in `out/nexus-shots/`).
- **Published 15 Dec 2026 (A64):** 1.1.2 is live on mod 40732 as file 191662 (main, primary): the mod version and this
  page's description saved (New in 1.1.2, the Patch 2.51 line under Compatibility, the "If it doesn't work" section);
  the zip (`CompletionTracker-1.1.2.zip`, sha256 0bda5943...75f8, built at 627e978, tag `v1.1.2` at 30886fc) uploaded
  as an update of the 1.1.1 file, which was archived, with the two "New in 1.1.2" lines as its changelog; the gallery is
  `v112-load-game` (thumbnail) and `v112-journal-tab`, and the three 1.1.1 images were deleted (their files stay in
  `out/nexus-shots/`). The first 1.1.2 candidate (f22be61) was held back under D47: its release shot showed the tab's
  tick icon over the percentage (fixed in 627e978, load test 22b).
- **1.1.2 quarantined (15 Dec 2026):** Nexus's automated safety check quarantined file 191662 (API file id 8535594)
  right after upload, so it cannot be downloaded until a moderator reviews it. VirusTotal: 0 of 66 engines flag the
  zip; its behaviour tags (macro-powershell, obfuscated, calls-wmi) come from `CompletionTracker-report.bat`, which runs
  PowerShell inline. 1.1.1 shipped the same DLL and passed, so the script file type is the likely trigger. Nexus asks
  that a quarantined file is not deleted (it breaks version history); a review is asked for by email to Nexus support
  with the mod link and, for compiled code, the source link and build steps. Fix decided under D70.
- **1.1.3 checked by comparison, not a load test (D73 (a), 15 Dec 2026):** the game install moved to 2.51 that day, so
  1.1.3 (312dc0e) could not be load tested on 2.5. It was compared byte by byte with rc2 (627e978, load test 22b pass):
  the mod zip lacks only the report `.bat`; every redscript and Lua file is identical; the DLL differs in 7 bytes, its
  semver constant and two build timestamps. Not covered: RED4ext reporting the new version in its log.
- **Uploaded 15 Dec 2026 (A71):** the mod's version and description saved as 1.1.3 (New in 1.1.3, the "If it doesn't
  work" section pointing to the optional file); `CompletionTracker-1.1.3.zip` (sha256 d4ba88f1...0b23, built at 312dc0e,
  tag `v1.1.3`) uploaded as an update of the quarantined 1.1.2 file, which was archived, as Main and primary;
  `CompletionTracker-report-script-1.1.3.zip` (sha256 7141524f...a649) added as the Optional file "Completion Tracker
  report script". Both files were in Nexus's virus scan when uploaded.
- **Scan result (15 Dec 2026, 15:07):** the 1.1.3 main file passed Nexus's scan and is downloadable as file id 191707;
  the optional report-script file was quarantined, as the bare `.bat` was expected to be. A review is asked of Nexus
  support by email (T75); until then the page's GitHub link is the script's source.
- **Review asked (T75, 15 Dec 2026, 13:33 UTC):** the email to Nexus support asking for a review of the quarantined
  report-script file was sent with the drafted text. D77 (a): nothing on the page changes while it waits.
- **1.2.0 and 1.1.4 uploaded (A82, 15 Dec 2026):** after load test 26 passed at 2560x1440. 1.2.0 is a new main file,
  "Completion Tracker (game 2.51)", primary (zip sha256 c53964ac...0eec5, tag v1.2.0 at f5de74d). 1.1.4 updates the 2.5
  main file, renamed "Completion Tracker (game 2.5)", archiving 1.1.3 (tag v1.1.4 at f0fa3c5). Mod version 1.2.0; the
  description gained New in 1.2.0, the Old saves paragraph and the 2.51/2.5 Compatibility lines; the 2.51 Load Game
  shot was added to the gallery. 1.2.1 is held: load test 27 passed every check but the Load Game list was slow on
  first open with the plugin reading saves (a fix is in progress).
- **Report script 1.2.0 uploaded (D86 (a), 15 Dec 2026):** the optional file "Completion Tracker report script" was
  updated to 1.2.0 (`CompletionTracker-report-script-1.2.0.zip`, sha256 39df41f7...8012, main 27d7ac6), archiving the
  quarantined 1.1.3 copy. The script now sits at the zip's top level and asks for the game folder's path when it is not
  inside it; the live "If it doesn't work" text says so. The review asked of Nexus support on 15 Dec covered the 1.1.3
  copy, so the user sends support a follow-up naming the replacement.
- **Report script moved to GitHub only (15 Dec 2026, the user's call):** faults are expected to be rare, and a
  quarantined file puts a warning on the whole mod's page, so the optional Nexus file was taken off and "If it doesn't
  work" links to `mod/completion_tracker/CompletionTracker-report.bat` on GitHub instead. The support review (D77) and its
  follow-up were dropped with it.
- **Report script run on a real install (T87, 16 Dec 2026):** copied to a Desktop outside the game folder, it asked for
  the folder, took the pasted path ("Game folder found from: pasted path") and read every version, all 15 mod files
  (the RED4ext plugin missing, as 1.2.0 ships without it) and the RED4ext, redscript and CET logs. Game paths showed as
  `<game>`, and no user or machine name was in the report. It also showed a fault: the report went to
  `%USERPROFILE%\Desktop`, not the Desktop Explorer shows (the personal OneDrive's), because a signed-in work OneDrive
  set `%OneDrive%` to a folder with no Desktop. Fixed the same day: the script asks Windows for its Desktop folder.
- **Load test 31 (1.2.1 rc4, 16 Dec 2026):** zip `CompletionTracker-1.2.1.zip` sha256 8957b2de...fd98f, 17 files, at
  256b9c5 (rebased onto main later with page-doc changes only). Passed: the address check, loading (19 plugins,
  redscript 0 errors, journal 82 of 343), reads becoming row figures (about 1.1 s), figures kept on reopening, a
  lifepath header and the Cross Progression button emptying the panel (by mouse and keyboard), a save's figures coming
  back after a header, a count switch dropping the kept reads, and rc3's opening speed and held-Down scrolling. Pad
  focus (D91 (b), the user on an Xbox 360 pad, 16 Dec): a row, Cross Progression, a row again and both lifepath
  headers all behave as by mouse, and the pad reaches the button and the headers. The game's "Logged in" box stayed
  open after the button step; that is the GOG popup, which the game opens and closes only on a press
  (`GogLogin` in loadGameMenu.script), and our hover callback never touches it. A save overwritten in play (D90 (a)) passed
  on a throwaway save the port session made: the row and panel showed the new figures from the first frame. A
  plugin read is matched on play time, row key and the save's write time together, so an overwritten slot reads
  again (static test).
- **1.2.1 uploaded (A89, 16 Dec 2026):** the load-tested zip (sha256 8957b2de...fd98f) went up as file 192099, an update
  of "Completion Tracker (game 2.51)" 1.2.0 (191750, archived), still the primary main file, with the mod version
  set to 1.2.1. File description and changelog are the "New in 1.2.1" lines above; the live description got the same
  section, "1.2.0 did not" in its 1.2.0 notes, the plugin line in Compatibility, and lost the 1.2.0 paragraph under
  "Old saves". The page read "Safe to use" afterwards.
- **Two comments answered and the NCPD line added (A97, A98, A99, 19 Dec 2026).** To "NCPD stays at 0/46 on 1.1.4": only the
  46 hustles with a journal entry count, and a question back about which kind was finished (`docs/counting.md`, NCPD
  scope); a finished "Reported Crime: ..." with the counter still at 0 would be a bug. To "does it alter the save file":
  no, and 12 saves searched with nothing of the mod in them. The live "What counts" list got the NCPD line above.
- **RED4ext 1.32.1 warning added (A101 (a), 19 Dec 2026).** The live Compatibility list got the REDmod and mod.io line above.
  Basis: RED4ext 1.32.2's release notes (pull request 177) and players' reports of script mods gone on 1.32.1. Not tested here:
  1.32.1 loaded the test install's script mods, which has no REDmods, and 1.32.2 had not been run yet.
- **1.2.1 on RED4ext 1.32.2 (port session, 19 Dec 2026, one load test on 2.51):** 22 plugins loaded, ours included, 0 RED4ext
  and 0 redscript errors, no crash, and the journal tab reads 6.7%. Not looked at: the Load Game figures. Not tested: the
  REDmod and mod.io fix itself, since nothing from mod.io was loaded.
- **1.2.2 load test and upload (A105, A106, D107 (a), 25 Dec 2026).** In 1.2.1 a clicked category row was never kept (run
  ct-rowclick121-A2; the cause is in `tests/test_journal_row_click.py`). Zip `CompletionTracker-1.2.2.zip`, sha256
  319b0ec4...5939f, 17 files, built at 1a3d2b9: `JournalTab.reds` and the plugin's version number are the only changes.
  Load test ct-rc122-A1 on 2.51 passed 8 of 8: a click selects, moves and clears; the tab clicked with the mouse from the
  right selects nothing; keys; the first filter; 0 redscript errors; the plugin loads as 1.2.2; an old save's figures; a
  lifepath heading shows no figures. It went up as file 195610, an update of "Completion Tracker (game 2.51)" 1.2.1
  (192099, archived), primary, with the mod version set to 1.2.2. The live description got the "New in 1.2.2" section and the
  two Compatibility changes above.
  1.1.4 for game 2.5 has the same click code and gets no fix, since a 2.5 build can't be tested here; the page says so.
- **Build path in the published plugins (D129 (b), 1 Jan 2027).** Seven Nexus files (1.0.0, 1.1.1 to 1.1.4, 1.2.1, 1.2.2) and the
  GitHub 1.0.0 file hold the build machine's user folder in `CompletionTracker.dll`: the file name in an assert of the SDK's
  `DynArray.hpp`. Checked on the GitHub download, and on Nexus by MD5 through its public API. 1.2.0 (no plugin) and the report
  scripts are clean. The builds since aeaf5f7 have no path, and `build_mod.py --check` reads any zip for one.
  Clean-up, when 1.3.0 is uploaded, each step with the user's yes: 1.3.0 replaces 1.2.2; 1.1.4 and the GitHub file are replaced
  by copies with only that text blanked (`out/blanked/`, sha256 ed3f5ab4...5bd9 and 53218af4...4170; 246 bytes of text in the DLL,
  all else equal). Nexus authors can only archive a file, and archived files stay reachable through the API, so
  removing the old ones takes a request to Nexus support (<https://www.nexusmods.com/news/14538>).
  The request is approved (A130, 1 Jan 2027) and goes out only once 1.3.0 and the clean 1.1.4 are up. Route: the support address in
  Nexus's privacy policy (<https://help.nexusmods.com/article/20-privacy-policy>, last updated 5 Nov 2025), which also gives a right to ask
  for erasure of personal data, with an answer aimed at within a month. No page found states a rule or form for removing archived files.
- **1.3.0 released, 1 Jan 2027 (A135 to A138, D139 (a)).** File 199156, "Completion Tracker (game 2.51)", an update of 1.2.2, which was
  archived (zip sha256 a166696e...43df, tag v1.3.0 at 1702395). Just before it, the blanked 1.1.4 went up as file 199155 and archived
  191749: in that order, because each upload also sets the version shown on the page. Both kept the requirement list of the file they
  updated, checked with `status` afterwards, so `require` was not needed. Page text and changelog were sent with `nexus-author.py`.
  Gallery: three new 1920x1080 shots (Load Game, the thumbnail; a category's missions; a mission page). The two old Load Game shots
  (both showed Main out of 41; the second one: A140) and the old journal shot are hidden ("Hide from gallery" in the edit page's Media step), not deleted. The GitHub v1.0.0 asset is replaced by the
  blanked copy, and its public download was checked by sha256 (53218af4...4170). All seven old Nexus files are archived; the removal
  request went to Nexus support by email on 1 Jan 2027 (A130), as an erasure request; their answer is the step that is left.
