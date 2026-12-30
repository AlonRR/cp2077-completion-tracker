// See savereader.hpp. Every layout fact is a constant or a comment here, matching tracker/save_container.py and
// tracker/save_journal.py; a game-version difference is an edit in both, kept equal by tests/test_native_savereader.py.
#include "savereader.hpp"

#include <cstring>
#include <fstream>
#include <unordered_set>

#ifdef _WIN32
#include <filesystem>
#endif

namespace ctsave {
namespace {

const char kChunkTableMagic[] = "FZLC";
const char kChunkMagic[] = "4ZLX";
const char kNodeTableMagic[] = "EDON";
const char kTrailerMagic[] = "ENOD";

const std::size_t kEntrySize = 15;  // u32 hash, u32 state, 7 bytes not decoded

std::uint32_t U32(const std::uint8_t* p) {
    return std::uint32_t(p[0]) | (std::uint32_t(p[1]) << 8) | (std::uint32_t(p[2]) << 16) | (std::uint32_t(p[3]) << 24);
}

std::int32_t I32(const std::uint8_t* p) {
    std::uint32_t u = U32(p);
    std::int32_t v;
    std::memcpy(&v, &u, sizeof v);
    return v;
}

bool Magic(const std::uint8_t* raw, std::size_t size, std::size_t at, const char* m) {
    return at <= size && size - at >= 4 && std::memcmp(raw + at, m, 4) == 0;
}

// CDPR packed int: first byte = sign 0x80, continue 0x40, 6 bits; later bytes 7 bits + continue 0x80.
bool PackedInt(const std::uint8_t* b, std::size_t size, std::size_t& i, long long& out) {
    if (i >= size) return false;
    std::uint8_t c = b[i++];
    bool neg = (c & 0x80) != 0;
    long long val = c & 0x3F;
    int shift = 6;
    bool more = (c & 0x40) != 0;
    while (more) {
        if (i >= size || shift > 56) return false;
        c = b[i++];
        val |= static_cast<long long>(c & 0x7F) << shift;
        shift += 7;
        more = (c & 0x80) != 0;
    }
    out = neg ? -val : val;
    return true;
}

// The node name, compared to an ASCII name: negative length = ASCII bytes, positive = UTF-16LE code units.
bool NameEquals(const std::uint8_t* b, std::size_t size, std::size_t& i, const std::string& want, bool& equal) {
    long long n = 0;
    if (!PackedInt(b, size, i, n)) return false;
    if (n < 0) {
        std::size_t len = static_cast<std::size_t>(-n);
        if (len > size - i) return false;
        equal = len == want.size() && std::memcmp(b + i, want.data(), len) == 0;
        i += len;
    } else {
        std::size_t len = static_cast<std::size_t>(n);
        if (len > (size - i) / 2) return false;
        equal = len == want.size();
        for (std::size_t k = 0; equal && k < len; ++k) {
            std::uint16_t cu = std::uint16_t(b[i + 2 * k]) | (std::uint16_t(b[i + 2 * k + 1]) << 8);
            equal = cu == static_cast<unsigned char>(want[k]);
        }
        i += 2 * len;
    }
    return true;
}

Result Fail(const std::string& msg) {
    Result r;
    r.error = msg;
    return r;
}

}  // namespace

// Adds the 255-continued length bytes at src[ip...] to len; false when the input ends first.
static bool Lz4ExtendLength(const std::uint8_t* src, std::size_t srcSize, std::size_t& ip, std::size_t& len) {
    std::uint8_t s;
    do {
        if (ip >= srcSize) return false;
        s = src[ip++];
        len += s;
    } while (s == 255);
    return true;
}

long long Lz4DecompressBlock(const std::uint8_t* src, std::size_t srcSize, std::uint8_t* dst, std::size_t dstSize) {
    std::size_t ip = 0, op = 0;
    while (ip < srcSize) {
        std::uint8_t token = src[ip++];
        std::size_t lit = token >> 4;
        if (lit == 15 && !Lz4ExtendLength(src, srcSize, ip, lit)) return -1;
        if (lit > srcSize - ip || lit > dstSize - op) return -1;
        std::memcpy(dst + op, src + ip, lit);
        ip += lit;
        op += lit;
        if (ip == srcSize) break;  // the last sequence has literals only
        if (srcSize - ip < 2) return -1;
        std::size_t offset = std::size_t(src[ip]) | (std::size_t(src[ip + 1]) << 8);
        ip += 2;
        if (offset == 0 || offset > op) return -1;
        std::size_t len = token & 0x0F;
        if (len == 15 && !Lz4ExtendLength(src, srcSize, ip, len)) return -1;
        len += 4;
        if (len > dstSize - op) return -1;
        for (std::size_t k = 0; k < len; ++k, ++op) dst[op] = dst[op - offset];  // byte by byte: matches may overlap
    }
    return static_cast<long long>(op);
}

bool FindNode(const std::uint8_t* raw, std::size_t size, const std::string& name, std::vector<std::uint8_t>& payload,
              std::string& error) {
    // trailer: u32 node-table offset, "ENOD"
    if (size < 12 || !Magic(raw, size, size - 4, kTrailerMagic)) {
        error = "file does not end with ENOD";
        return false;
    }
    std::size_t tpos = U32(raw + size - 8);
    if (!Magic(raw, size, tpos, kNodeTableMagic)) {
        error = "no EDON node table at " + std::to_string(tpos);
        return false;
    }
    std::size_t i = tpos + 4;
    long long count = 0;
    if (!PackedInt(raw, size, i, count) || count < 0) {
        error = "node table damaged: count";
        return false;
    }
    bool found = false;
    long long nodeOffset = 0, nodeSize = 0, total = 0;
    for (long long k = 0; k < count; ++k) {
        bool eq = false;
        if (!NameEquals(raw, size, i, name, eq) || size - i < 16) {
            error = "node table damaged at node " + std::to_string(k);
            return false;
        }
        if (eq && !found) {
            found = true;
            nodeOffset = I32(raw + i + 8);
            nodeSize = I32(raw + i + 12);
        }
        i += 16;  // int32 next, child, offset, size
        ++total;
    }
    if (!found) {
        error = "no node named '" + name + "' in " + std::to_string(total) + " nodes";
        return false;
    }

    // chunk table: "FZLC", u32 count, per chunk u32 file offset, compressed size, decompressed size
    const std::uint8_t* hit = nullptr;
    for (std::size_t p = 0; p + 4 <= size; ++p) {
        if (std::memcmp(raw + p, kChunkTableMagic, 4) == 0) {
            hit = raw + p;
            break;
        }
    }
    if (hit == nullptr) {
        error = "no FZLC chunk table";
        return false;
    }
    std::size_t at = static_cast<std::size_t>(hit - raw);
    if (size - at < 8) {
        error = "chunk table damaged";
        return false;
    }
    std::uint32_t chunks = U32(raw + at + 4);
    if (chunks == 0) {
        error = "chunk table is empty";
        return false;
    }
    if ((size - at - 8) / 12 < chunks) {
        error = "chunk table damaged";
        return false;
    }
    // the first chunk's file offset is the address of the data's first byte; chunk k's data follows chunk k-1's
    const std::uint8_t* table = raw + at + 8;
    long long base = U32(table);
    long long start = nodeOffset - base;
    if (start < 0 || nodeSize < 0) {
        error = "node '" + name + "' lies outside the data";
        return false;
    }
    long long end = start + nodeSize;
    payload.assign(static_cast<std::size_t>(nodeSize), 0);
    long long dataPos = 0;  // address (minus base) of the current chunk's first byte
    std::vector<std::uint8_t> piece;
    for (std::uint32_t k = 0; k < chunks && dataPos < end; ++k) {
        std::size_t off = U32(table + 12 * k), csize = U32(table + 12 * k + 4), dsize = U32(table + 12 * k + 8);
        long long chunkEnd = dataPos + static_cast<long long>(dsize);
        if (chunkEnd > start) {  // this chunk holds part of the node: decompress it
            if (csize < 8 || !Magic(raw, size, off, kChunkMagic) || csize > size - off) {
                error = "chunk at " + std::to_string(off) + " lacks 4ZLX";
                return false;
            }
            piece.assign(dsize, 0);
            long long got = Lz4DecompressBlock(raw + off + 8, csize - 8, piece.data(), dsize);
            if (got != static_cast<long long>(dsize)) {
                error = "chunk at " + std::to_string(off) + ": LZ4 failed";
                return false;
            }
            long long from = start > dataPos ? start : dataPos;
            long long to = end < chunkEnd ? end : chunkEnd;
            std::memcpy(payload.data() + (from - start), piece.data() + (from - dataPos), static_cast<std::size_t>(to - from));
        }
        dataPos = chunkEnd;
    }
    if (dataPos < end) {
        error = "node '" + name + "' lies outside the data";
        return false;
    }
    return true;
}

Result ParseJournal(const std::uint8_t* d, std::size_t size) {
    // u32 node id, u32 count, count x (u32 hash, u32 state, 7 bytes), u32 tracked quest hash, then a tail not decoded
    if (size < 8) return Fail("offset 0: need 8 header bytes, " + std::to_string(size) + " present");
    std::uint32_t count = U32(d + 4);
    std::size_t pos = 8;
    if (size - pos < 4 || (size - pos - 4) / kEntrySize < count)  // size >= 8, so size - pos cannot wrap
        return Fail("offset 8: count " + std::to_string(count) + " does not fit the node");
    Result r;
    r.entries.reserve(count);
    std::unordered_set<std::uint32_t> seen;
    seen.reserve(count * 2);
    for (std::uint32_t k = 0; k < count; ++k, pos += kEntrySize) {
        std::uint32_t h = U32(d + pos), state = U32(d + pos + 4);
        if (state < 1 || state > 4)
            return Fail("offset " + std::to_string(pos + 4) + ": state " + std::to_string(state) + " in entry " +
                        std::to_string(k));
        if (!seen.insert(h).second)
            return Fail("offset " + std::to_string(pos) + ": duplicate hash " + std::to_string(h));
        r.entries.push_back({h, state, U32(d + pos + 8)});
    }
    r.tracked = U32(d + pos);
    r.ok = true;
    return r;
}

Result ReadJournal(const std::uint8_t* raw, std::size_t size) {
    std::vector<std::uint8_t> payload;
    std::string error;
    if (!FindNode(raw, size, "JournalManager", payload, error)) return Fail(error);
    return ParseJournal(payload.data(), payload.size());
}

static bool ReadWhole(const std::string& path, std::vector<std::uint8_t>& raw) {
#ifdef _WIN32
    std::ifstream f(std::filesystem::u8path(path), std::ios::binary);
#else
    std::ifstream f(path, std::ios::binary);
#endif
    if (!f) return false;
    raw.assign((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    return true;
}

Result ReadJournalFile(const std::string& path) {
    std::vector<std::uint8_t> raw;
    if (!ReadWhole(path, raw)) return Fail("cannot open " + path);
    return ReadJournal(raw.data(), raw.size());
}

bool ReadNodeFile(const std::string& path, const std::string& name, std::vector<std::uint8_t>& payload) {
    std::vector<std::uint8_t> raw;
    std::string error;
    return ReadWhole(path, raw) && FindNode(raw.data(), raw.size(), name, payload, error);
}

}  // namespace ctsave
