// Test driver for savereader:
//   savereader_cli <sav.dat>                                  "hash<TAB>state" per journal entry, or "ERROR<TAB>..." and exit 1
//   savereader_cli --sidecar <folder> [--vehicles] [--mods]   the sidecar JSON of one save folder (scan.hpp)
#include <cstdio>
#include <cstring>

#include "savereader.hpp"
#include "scan.hpp"

int main(int argc, char** argv) {
    if (argc >= 3 && std::strcmp(argv[1], "--sidecar") == 0) {
        ctsave::Switches sw;
        for (int k = 3; k < argc; ++k) {
            if (std::strcmp(argv[k], "--vehicles") == 0) sw.countVehicleOffers = true;
            if (std::strcmp(argv[k], "--mods") == 0) sw.countModQuests = true;
        }
        std::printf("%s\n", ctsave::ScanSaveFolder(argv[2], sw).c_str());
        return 0;
    }
    if (argc != 2) {
        std::printf("ERROR\tusage: savereader_cli <sav.dat> | --sidecar <folder> [--vehicles] [--mods]\n");
        return 1;
    }
    ctsave::Result r = ctsave::ReadJournalFile(argv[1]);
    if (!r.ok) {
        std::printf("ERROR\t%s\n", r.error.c_str());
        return 1;
    }
    for (const auto& e : r.entries) std::printf("%u\t%u\n", e.hash, e.state);
    return 0;
}
