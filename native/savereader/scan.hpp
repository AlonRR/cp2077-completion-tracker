// The per-save scan of the D9 (b) plugin: the same sidecar JSON tracker/scan.py writes (docs/scanner.md), from one save
// folder. Classes come from quest_classes.generated.hpp (count.lua run at build time), so no counting rule lives here:
// this file only adds states up per class. tests/test_native_savereader.py holds it equal to scan.py.
#pragma once

#include <map>
#include <set>
#include <string>

namespace ctsave {

struct Switches {
    bool countVehicleOffers = false;  // D13: off by default
    bool countModQuests = false;      // D15: off by default
    bool countPhantomLiberty = true;  // settings.lua: on by default; off takes ep1 out of overall (bridge.lua)
    // The running game has Phantom Liberty (IsEP1(), from the plugin's caller): it is counted as the live journal counts
    // it, even on a save made before the DLC (no EP1 tag, no ep1 entries). Off for scan.py's offline reading.
    bool gameHasPhantomLiberty = false;
    bool countEachEnding = false;  // D119: the twelve ending missions one by one, not as one
    // endings.json: per playthrough (endings.lua's fingerprint) the ending missions the mod saw finished.
    std::map<std::string, std::set<std::string>> endingsSeen;
};

// The sidecar JSON for the save folder at `folder` (UTF-8 path). Never throws: a save that cannot be read gives
// {"ok": false, "error": ...}. Reads sav.dat and metadata.*.json only, for reading.
std::string ScanSaveFolder(const std::string& folder, const Switches& switches);

// What a load-screen row knows of its save (SaveMetadataInfo): the folder name is not among it.
struct SaveQuery {
    std::string internalName;   // matched against each folder's metadata "name" (the folder name)
    std::string playthroughID;  // with the play time, when the name does not match
    long long playTimeSeconds = 0;
    bool gameHasPhantomLiberty = false;  // not for matching: carried to Switches for the scan
};

// The name of the save folder under `savesDir` the row belongs to, or "" when none matches. Reads metadata.*.json only.
std::string FindSaveFolder(const std::string& savesDir, const SaveQuery& query);

// The counting switches from the CET mod's settings.json, and endings.json beside it; the defaults (both off) when absent or unreadable.
Switches ReadSwitches(const std::string& settingsPath);

// The count settings as one text, stored beside a save's figures: a differing one means they were counted otherwise. With each
// ending counted, the number of endings the mod remembers is in it, as a new one changes older saves' figures too.
std::string SwitchSignature(const Switches& switches);

}  // namespace ctsave
