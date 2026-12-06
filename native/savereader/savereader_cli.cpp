// Test driver for savereader:
//   savereader_cli <sav.dat>                                  "hash<TAB>state" per journal entry, or "ERROR<TAB>..." and exit 1
//   savereader_cli --sidecar <folder> [--vehicles] [--mods] [--no-pl] [--game-pl]   one save folder's sidecar JSON
//   savereader_cli --find <saves dir> <internalName> <playthroughID> <playTime s>   the matching folder, or an empty line
//   savereader_cli --switches <settings.json>                 the counting switches
//   savereader_cli --queue    stdin commands: req <name> <playthrough> <s> | work | take <ticket>; one answer per line
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "savereader.hpp"
#include "scan.hpp"
#include "../plugin/scan_queue.hpp"

#include <iostream>
#include <sstream>
#include <string>

int main(int argc, char** argv) {
    if (argc >= 3 && std::strcmp(argv[1], "--sidecar") == 0) {
        ctsave::Switches sw;
        for (int k = 3; k < argc; ++k) {
            if (std::strcmp(argv[k], "--vehicles") == 0) sw.countVehicleOffers = true;
            if (std::strcmp(argv[k], "--mods") == 0) sw.countModQuests = true;
            if (std::strcmp(argv[k], "--no-pl") == 0) sw.countPhantomLiberty = false;
            if (std::strcmp(argv[k], "--game-pl") == 0) sw.gameHasPhantomLiberty = true;
        }
        std::printf("%s\n", ctsave::ScanSaveFolder(argv[2], sw).c_str());
        return 0;
    }
    if (argc == 6 && std::strcmp(argv[1], "--find") == 0) {  // a "-" stands for an empty field
        ctsave::SaveQuery q;
        q.internalName = std::strcmp(argv[3], "-") ? argv[3] : "";
        q.playthroughID = std::strcmp(argv[4], "-") ? argv[4] : "";
        q.playTimeSeconds = std::atoll(argv[5]);
        std::printf("%s\n", ctsave::FindSaveFolder(argv[2], q).c_str());
        return 0;
    }
    if (argc == 3 && std::strcmp(argv[1], "--switches") == 0) {
        ctsave::Switches sw = ctsave::ReadSwitches(argv[2]);
        std::printf("vehicles=%d mods=%d pl=%d\n", sw.countVehicleOffers ? 1 : 0, sw.countModQuests ? 1 : 0,
                    sw.countPhantomLiberty ? 1 : 0);
        return 0;
    }
    if (argc == 2 && std::strcmp(argv[1], "--queue") == 0) {
        ctsave::ScanQueue q;
        std::string line;
        while (std::getline(std::cin, line)) {
            std::istringstream in(line);
            std::string cmd;
            in >> cmd;
            if (cmd == "req") {
                ctsave::SaveQuery sq;
                in >> sq.internalName >> sq.playthroughID >> sq.playTimeSeconds;
                std::printf("%d\n", q.Push(sq));
            } else if (cmd == "work") {
                ctsave::ScanJob job;
                if (q.Pop(job)) q.Finish(job.ticket, "done:" + std::to_string(job.ticket));
            } else if (cmd == "take") {
                int ticket = 0;
                in >> ticket;
                std::string r = q.Take(ticket);
                std::string compact;
                for (char c : r)
                    if (c != ' ') compact += c;
                std::printf("%s\n", compact.empty() ? "-" : compact.c_str());
            }
        }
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
