// Test driver for savereader: prints "hash<TAB>state" per journal entry, or "ERROR<TAB><message>" and exits 1.
#include <cstdio>

#include "savereader.hpp"

int main(int argc, char** argv) {
    if (argc != 2) {
        std::printf("ERROR\tusage: savereader_cli <sav.dat>\n");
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
