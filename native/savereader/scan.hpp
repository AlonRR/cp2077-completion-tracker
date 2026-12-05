// The per-save scan of the D9 (b) plugin: the same sidecar JSON tracker/scan.py writes (docs/scanner.md), from one save
// folder. Classes come from quest_classes.generated.hpp (count.lua run at build time), so no counting rule lives here:
// this file only adds states up per class. tests/test_native_savereader.py holds it equal to scan.py.
#pragma once

#include <string>

namespace ctsave {

struct Switches {
    bool countVehicleOffers = false;  // D13: off by default
    bool countModQuests = false;      // D15: off by default
};

// The sidecar JSON for the save folder at `folder` (UTF-8 path). Never throws: a save that cannot be read gives
// {"ok": false, "error": ...}. Reads sav.dat and metadata.*.json only, for reading.
std::string ScanSaveFolder(const std::string& folder, const Switches& switches);

}  // namespace ctsave
