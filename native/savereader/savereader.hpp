// The save reader for the D9 (b) plugin: the JournalManager node of a Cyberpunk 2077 sav.dat, as {hash, state} pairs.
// A C++ port of tracker/save_container.py and tracker/save_journal.py (the reference; tests/test_native_savereader.py holds
// the two to the same output). Our own code only: no third-party sources, its own LZ4 block decoder. Read only: it never
// writes, and it reports damaged input as an error, never by throwing or reading out of bounds.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace ctsave {

struct Entry {
    std::uint32_t hash;   // the journal path hash (the catalogue's hash column)
    std::uint32_t state;  // gameJournalEntryState: 1 Inactive, 2 Active, 3 Succeeded, 4 Failed
    std::uint32_t time;   // when the state last changed, in game seconds (GetEntryTimestamp)
};

struct Result {
    bool ok = false;
    std::string error;            // set when !ok
    std::vector<Entry> entries;   // in file order
    std::uint32_t tracked = 0;    // the tracked quest's hash
};

// LZ4 block format (no frame). Returns the bytes written, or -1 on malformed input or an output overrun.
long long Lz4DecompressBlock(const std::uint8_t* src, std::size_t srcSize, std::uint8_t* dst, std::size_t dstSize);

// The payload of the first node called `name`; false with `error` set when absent or the container is damaged.
bool FindNode(const std::uint8_t* raw, std::size_t size, const std::string& name, std::vector<std::uint8_t>& payload,
              std::string& error);

// Parses a JournalManager payload (the measured 2.5 layout, docs/save-journal.md).
Result ParseJournal(const std::uint8_t* payload, std::size_t size);

// FindNode("JournalManager") then ParseJournal.
Result ReadJournal(const std::uint8_t* raw, std::size_t size);

// ReadJournal on a file, opened for reading only. The path is UTF-8.
Result ReadJournalFile(const std::string& path);

// FindNode on a file, opened for reading only. False when the file or the node cannot be read.
bool ReadNodeFile(const std::string& path, const std::string& name, std::vector<std::uint8_t>& payload);

}  // namespace ctsave
