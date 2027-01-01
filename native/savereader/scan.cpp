// See scan.hpp. Mirrors tracker/scan.py scan_one and count.lua M.count (the parts the class table does not settle).
#include "scan.hpp"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <set>
#include <unordered_map>
#include <vector>

#include "quest_classes.generated.hpp"
#include "savereader.hpp"

namespace ctsave {
namespace {

namespace fs = std::filesystem;

// path -> UTF-8 std::string under C++17 (tests, g++) and C++20 (the plugin, where u8string() is a u8string)
std::string U8(const fs::path& p) {
    auto s = p.u8string();  // u8string: the one call left
    return std::string(s.begin(), s.end());
}

const char* const kScannerVersion = "plugin-1";
const char* const kKeyFields[] = {"name",     "internalName", "timestamp", "timestampString", "playthroughID",
                                  "saveType", "playTime",     "level",     "gameVersion"};
const char* const kCategoryNames[] = {"main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"};
const int kCategories = 8;

// ---- a small JSON reader: enough to walk the metadata file and copy values verbatim ----------------------------------

struct Json {
    const std::string& s;
    std::size_t i = 0;
    bool bad = false;

    explicit Json(const std::string& text) : s(text) {}

    void Ws() {
        while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) ++i;
    }
    // A string at i; returns its decoded text for the simple escapes (keys and EP1 need no more).
    std::string String() {
        std::string out;
        if (i >= s.size() || s[i] != '"') {
            bad = true;
            return out;
        }
        ++i;
        while (i < s.size() && s[i] != '"') {
            if (s[i] == '\\') {
                if (++i >= s.size()) break;
                char c = s[i];
                if (c == 'u') {
                    i += 4;  // \uXXXX: kept out of the decoded text (no key or EP1 uses it)
                    out += '?';
                } else {
                    out += (c == 'n' ? '\n' : c == 't' ? '\t' : c);
                }
                ++i;
            } else {
                out += s[i++];
            }
        }
        if (i >= s.size()) {
            bad = true;
            return out;
        }
        ++i;
        return out;
    }
    // An object key and its colon; false (and bad) when the colon is missing.
    bool KeyColon() {
        String();
        Ws();
        if (i >= s.size() || s[i] != ':') {
            bad = true;
            return false;
        }
        ++i;
        return true;
    }
    // Skips an object or array whose opening bracket c is at s[i].
    void Container(char c, int depth) {
        char close = c == '{' ? '}' : ']';
        ++i;
        Ws();
        if (i < s.size() && s[i] == close) {
            ++i;
            return;
        }
        while (!bad) {
            Ws();
            if (c == '{' && !KeyColon()) return;
            Value(depth + 1);
            Ws();
            if (i < s.size() && s[i] == ',') {
                ++i;
                continue;
            }
            if (i < s.size() && s[i] == close) {
                ++i;
                return;
            }
            bad = true;
        }
    }
    // Skips a bare token (number, true, false, null) starting at start.
    void Bare(std::size_t start) {
        while (i < s.size() && s[i] != ',' && s[i] != '}' && s[i] != ']' && s[i] != ' ' && s[i] != '\n' &&
               s[i] != '\r' && s[i] != '\t')
            ++i;
        if (i == start) bad = true;
    }
    // Skips one value; returns [start, end) of its text.
    std::pair<std::size_t, std::size_t> Value(int depth = 0) {
        Ws();
        std::size_t start = i;
        if (depth > 64 || i >= s.size()) {
            bad = true;
            return {start, start};
        }
        char c = s[i];
        if (c == '"')
            String();
        else if (c == '{' || c == '[')
            Container(c, depth);
        else
            Bare(start);
        return {start, i};
    }
};

// Members of the object whose text is s[from, to): name -> value span. Empty on a malformed object.
std::vector<std::pair<std::string, std::pair<std::size_t, std::size_t>>> Members(const std::string& s, std::size_t from) {
    std::vector<std::pair<std::string, std::pair<std::size_t, std::size_t>>> out;
    Json j(s);
    j.i = from;
    j.Ws();
    if (j.i >= s.size() || s[j.i] != '{') return {};
    ++j.i;
    j.Ws();
    if (j.i < s.size() && s[j.i] == '}') return out;
    while (true) {
        j.Ws();
        std::string name = j.String();
        j.Ws();
        if (j.bad || j.i >= s.size() || s[j.i] != ':') return {};
        ++j.i;
        auto span = j.Value();
        if (j.bad) return {};
        out.push_back({name, span});
        j.Ws();
        if (j.i < s.size() && s[j.i] == ',') {
            ++j.i;
            continue;
        }
        if (j.i < s.size() && s[j.i] == '}') return out;
        return {};
    }
}

bool FullyValid(const std::string& s) {
    Json j(s);
    j.Value();
    j.Ws();
    return !j.bad && j.i == s.size();
}

struct Metadata {
    bool present = false;
    std::vector<std::string> warnings;
    std::unordered_map<std::string, std::string> raw;  // key field -> JSON text of its value
    bool ep1 = false;                                   // "EP1" in additionalContentIds
};

std::string Escape(const std::string& in) {
    std::string out;
    for (unsigned char c : in) {
        if (c == '"' || c == '\\') {
            out += '\\';
            out += char(c);
        } else if (c < 0x20) {
            char buf[8];
            std::snprintf(buf, sizeof buf, "\\u%04x", c);
            out += buf;
        } else {
            out += char(c);
        }
    }
    return out;
}

// The metadata.*.json files directly inside folder.
static std::vector<fs::path> MetadataFiles(const fs::path& folder) {
    std::vector<fs::path> files;
    std::error_code ec;
    for (fs::directory_iterator it(folder, ec), end; !ec && it != end; it.increment(ec)) {
        std::string n = U8(it->path().filename());
        if (n.size() > 14 && n.compare(0, 9, "metadata.") == 0 && n.compare(n.size() - 5, 5, ".json") == 0)
            files.push_back(it->path());
    }
    return files;
}

// Where the "metadata" member starts inside the Data object at dataAt; false when there is none.
static bool FindInData(const std::string& text, std::size_t dataAt, std::size_t& metaAt) {
    bool found = false;
    for (auto& d : Members(text, dataAt))
        if (d.first == "metadata") {
            metaAt = d.second.first;
            found = true;
        }
    return found;
}

// Where the metadata object starts: the top level, or inside every "Data" wrapper. False (with a warning) when a
// wrapper holds none.
static bool LocateMetadata(const std::string& text, const std::string& name, Metadata& m, std::size_t& metaAt) {
    for (auto& kv : Members(text, 0)) {
        if (kv.first != "Data") continue;
        if (FindInData(text, kv.second.first, metaAt)) continue;
        m.warnings.push_back("metadata unreadable (" + name + "): no metadata in Data");
        return false;
    }
    return true;
}

// Sets m.ep1 when the additionalContentIds array whose span is [from, to) lists "EP1".
static void ScanContentIds(const std::string& text, std::size_t from, std::size_t to, Metadata& m) {
    Json arr(text);
    arr.i = from + 1;
    while (!arr.bad && arr.i < to) {
        arr.Ws();
        if (arr.i < text.size() && text[arr.i] == '"') {
            if (arr.String() == "EP1") m.ep1 = true;
        } else {
            arr.Value();
        }
        arr.Ws();
        if (arr.i < text.size() && (text[arr.i] == ',' || text[arr.i] == ']')) ++arr.i;
    }
}

Metadata ReadMetadata(const fs::path& folder) {
    Metadata m;
    std::vector<fs::path> files = MetadataFiles(folder);
    if (files.empty()) {
        m.warnings.push_back("no metadata json in the save folder");
        return m;
    }
    std::sort(files.begin(), files.end());
    std::string name = U8(files[0].filename());
    std::ifstream f(files[0], std::ios::binary);
    std::string text((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    if (text.size() >= 3 && (unsigned char)text[0] == 0xEF && (unsigned char)text[1] == 0xBB) text.erase(0, 3);
    if (!f.good() && !f.eof()) {
        m.warnings.push_back("metadata unreadable (" + name + "): read failed");
        return m;
    }
    if (!FullyValid(text)) {
        m.warnings.push_back("metadata unreadable (" + name + "): not JSON");
        return m;
    }
    std::size_t metaAt = 0;
    if (!LocateMetadata(text, name, m, metaAt)) return m;
    Json probe(text);
    probe.i = metaAt;
    probe.Ws();
    if (probe.i >= text.size() || text[probe.i] != '{') {
        m.warnings.push_back("metadata unreadable (" + name + "): metadata is not an object");
        return m;
    }
    m.present = true;
    for (auto& kv : Members(text, metaAt)) {
        std::string value = text.substr(kv.second.first, kv.second.second - kv.second.first);
        m.raw[kv.first] = value;
        if (kv.first == "additionalContentIds" && !value.empty() && value[0] == '[')
            ScanContentIds(text, kv.second.first, kv.second.second, m);
    }
    return m;
}

struct Bucket {
    int done = 0, total = 0, failed = 0;
    void Add(std::uint32_t state) {
        ++total;
        if (state == 3 || state == 4) ++done;  // D3: Succeeded and Failed are done
        if (state == 4) ++failed;
    }
};

std::string BucketJson(const Bucket& b) {
    std::string pct = "null";
    if (b.total > 0) {
        long long p10 = (2000LL * b.done + b.total) / (2LL * b.total);  // count.lua: floor(done/total*1000 + 0.5)
        pct = std::to_string(p10 / 10) + "." + std::to_string(p10 % 10);
    }
    return "{\"done\": " + std::to_string(b.done) + ", \"total\": " + std::to_string(b.total) +
           ", \"failed\": " + std::to_string(b.failed) + ", \"pct\": " + pct + "}";
}

std::string ReadText(const fs::path& p) {
    std::ifstream f(p, std::ios::binary);
    if (!f) return std::string();
    std::string text((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    if (text.size() >= 3 && (unsigned char)text[0] == 0xEF && (unsigned char)text[1] == 0xBB) text.erase(0, 3);
    return text;
}

std::string DecodeString(const std::string& raw) {
    Json j(raw);
    std::string s = j.String();
    return j.bad ? std::string() : s;
}

}  // namespace

std::string FindSaveFolder(const std::string& savesDirUtf8, const SaveQuery& q) {
    struct Candidate {
        std::string folder, name, playthrough;
        double played = -1;
    };
    std::vector<Candidate> all;
    std::error_code ec;
    for (fs::directory_iterator it(fs::u8path(savesDirUtf8), ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code ec2;
        if (!it->is_directory(ec2)) continue;
        Metadata m = ReadMetadata(it->path());
        if (!m.present) continue;
        Candidate c;
        c.folder = U8(it->path().filename());
        if (m.raw.count("name")) c.name = DecodeString(m.raw["name"]);
        if (m.raw.count("playthroughID")) c.playthrough = DecodeString(m.raw["playthroughID"]);
        if (m.raw.count("playTime")) c.played = std::strtod(m.raw["playTime"].c_str(), nullptr);
        all.push_back(c);
    }
    std::sort(all.begin(), all.end(), [](const Candidate& a, const Candidate& b) { return a.folder < b.folder; });
    if (!q.internalName.empty())
        for (const auto& c : all)
            if (c.name == q.internalName) return c.folder;
    if (!q.playthroughID.empty() && q.playTimeSeconds > 0)
        for (const auto& c : all)
            if (c.playthrough == q.playthroughID && c.played >= 0 && (long long)c.played == q.playTimeSeconds)
                return c.folder;
    // One second off (a rounding of the Double on either side), taken only when a single save is that close.
    if (!q.playthroughID.empty() && q.playTimeSeconds > 0) {
        const Candidate* near = nullptr;
        int count = 0;
        for (const auto& c : all) {
            if (c.playthrough != q.playthroughID || c.played < 0) continue;
            long long d = (long long)c.played - q.playTimeSeconds;
            if (d == 1 || d == -1) {
                near = &c;
                ++count;
            }
        }
        if (count == 1) return near->folder;
    }
    return std::string();
}

static std::map<std::string, std::set<std::string>> ReadEndings(const fs::path& file) {
    std::map<std::string, std::set<std::string>> out;
    std::string text = ReadText(file);
    if (text.empty() || !FullyValid(text)) return out;
    for (auto& kv : Members(text, 0)) {
        std::size_t at = kv.second.first, end = kv.second.second;
        while ((at = text.find('"', at)) < end) {  // npos is past any end
            std::size_t close = text.find('"', at + 1);
            if (close >= end) break;
            out[kv.first].insert(text.substr(at + 1, close - at - 1));
            at = close + 1;
        }
    }
    return out;
}

Switches ReadSwitches(const std::string& settingsPath) {
    Switches sw;
    sw.endingsSeen = ReadEndings(fs::u8path(settingsPath).parent_path() / "endings.json");
    std::string text = ReadText(fs::u8path(settingsPath));
    if (text.empty() || !FullyValid(text)) return sw;
    for (auto& kv : Members(text, 0)) {
        bool on = text.compare(kv.second.first, 4, "true") == 0;
        if (kv.first == "count_vehicle_offers") sw.countVehicleOffers = on;
        if (kv.first == "count_mod_quests") sw.countModQuests = on;
        if (kv.first == "count_each_ending") sw.countEachEnding = on;
        if (kv.first == "count_phantom_liberty") sw.countPhantomLiberty = on;
    }
    return sw;
}

std::string SwitchSignature(const Switches& sw) {
    std::string out = std::string("pl") + (sw.countPhantomLiberty ? "1" : "0") + "-veh" + (sw.countVehicleOffers ? "1" : "0") +
                      "-mod" + (sw.countModQuests ? "1" : "0") + "-end" + (sw.countEachEnding ? "1" : "0");
    if (sw.countEachEnding) {
        std::size_t seen = 0;
        for (const auto& kv : sw.endingsSeen) seen += kv.second.size();
        out += "." + std::to_string(seen);
    }
    return out;
}

// Adam Smasher's access token, the item an ending leaves: a record id is the crc32 of "Keycards.q116_smasher_keycard", its
// length, then three zero bytes.
static bool HasEndingItem(const std::string& save) {
    static const std::uint8_t id[8] = {0xD2, 0x82, 0x67, 0x03, 0x1D, 0, 0, 0};
    std::vector<std::uint8_t> inv;
    if (!ReadNodeFile(save, "inventory", inv)) return false;
    return std::search(inv.begin(), inv.end(), std::begin(id), std::end(id)) != inv.end();
}

std::string ScanSaveFolder(const std::string& folderUtf8, const Switches& sw) {
    fs::path folder = fs::u8path(folderUtf8);
    Metadata meta = ReadMetadata(folder);

    std::string key = "{";
    for (std::size_t k = 0; k < sizeof kKeyFields / sizeof *kKeyFields; ++k) {
        auto it = meta.raw.find(kKeyFields[k]);
        key += std::string(k ? ", " : "") + "\"" + kKeyFields[k] + "\": " + (it == meta.raw.end() ? "null" : it->second);
    }
    key += "}";
    std::string warnings = "[";
    for (std::size_t k = 0; k < meta.warnings.size(); ++k) warnings += (k ? ", \"" : "\"") + Escape(meta.warnings[k]) + "\"";
    warnings += "]";
    std::string base = "\"scanner_version\": \"" + std::string(kScannerVersion) + "\", \"catalogue_hash\": \"" +
                       kCatalogueHash + "\", \"folder\": \"" + Escape(U8(folder.filename())) + "\", \"key\": " + key +
                       ", \"warnings\": " + warnings;

    Result journal = ReadJournalFile(U8(folder / "sav.dat"));
    if (!journal.ok) return "{\"ok\": false, " + base + ", \"error\": \"" + Escape(journal.error) + "\"}";

    std::unordered_map<std::uint32_t, std::uint32_t> states;
    states.reserve(journal.entries.size() * 2);
    for (const auto& e : journal.entries) states[e.hash] = e.state;

    // The playthrough's fingerprint (endings.lua), empty while it is too early for an ending; then what is known of its endings.
    std::string mark;
    for (std::uint32_t h : kEndingMarks) {
        const Entry* found = nullptr;
        for (const auto& e : journal.entries)
            if (e.hash == h && e.state == 3 && e.time > 0) found = &e;
        if (!found) {
            mark.clear();
            break;
        }
        mark += (mark.empty() ? "" : "-") + std::to_string(found->time);
    }
    const std::set<std::string> none;
    auto seenAt = sw.endingsSeen.find(mark);
    const std::set<std::string>& seen = mark.empty() || seenAt == sw.endingsSeen.end() ? none : seenAt->second;
    bool endingDone = false, endingMet = false;
    for (const auto& e : kEndings) {
        auto it = states.find(e.hash);
        std::uint32_t state = it == states.end() ? 1 : it->second;
        if (state >= 2) endingMet = true;
        if (e.epilogue && state >= 3) endingDone = true;
    }
    // the item comes before the ending is over, so it tells only back in the world
    if (!sw.countEachEnding && !endingDone && !endingMet && !mark.empty()) endingDone = HasEndingItem(U8(folder / "sav.dat"));

    bool dlc = meta.ep1 || sw.gameHasPhantomLiberty;
    int inCatalogue = 0, rows = 0;
    for (const auto& r : kQuestClasses) {
        ++rows;
        bool inSave = states.count(r.hash) != 0;
        if (inSave) ++inCatalogue;
        if (inSave && r.ep1Any) dlc = true;
    }

    // Of each group (count.lua's M.ONE_OF) one quest counts: the one that got furthest, the first when none was met.
    auto rank = [&](const QuestClassRow& r) {
        auto it = states.find(r.hash);
        return it == states.end() || it->second < 2 ? 0 : it->second == 2 ? 1 : 2;  // 2 = Active, 3 and 4 = done
    };
    const QuestClassRow* best[kGroups + 1] = {};
    for (const auto& r : kQuestClasses)
        if (r.group && (!best[r.group] || rank(r) > rank(*best[r.group]))) best[r.group] = &r;

    Bucket cats[kCategories], overall;
    for (const auto& r : kQuestClasses) {
        auto it = states.find(r.hash);
        bool inSave = it != states.end();
        if (r.group && best[r.group] != &r) continue;
        if (!r.vanilla && !inSave) continue;  // a mod's row counts only when this save holds it
        std::uint32_t state = inSave ? it->second : 1;  // absent = Inactive
        int cls = sw.countVehicleOffers ? r.clsOn : r.clsOff;
        if (cls == kClass_excluded) continue;
        const EndingRow* ending = nullptr;
        for (const auto& e : kEndings)
            if (e.hash == r.hash) ending = &e;
        if (ending && !sw.countEachEnding) continue;  // added once, below
        if (ending && state < 3 && seen.count(ending->path)) state = 3;
        if (!dlc && (cls == kClass_ep1 || (cls == kClass_mods && r.ep1Flag))) continue;
        cats[cls].Add(state);
        if (cls != kClass_mods || sw.countModQuests) overall.Add(state);
    }
    if (!sw.countEachEnding) {
        cats[kClass_main].Add(endingDone ? 3 : 1);
        overall.Add(endingDone ? 3 : 1);
    }
    if (!sw.countPhantomLiberty) {  // bridge.lua M.build: the overall figure leaves the ep1 bucket out
        overall.done -= cats[kClass_ep1].done;
        overall.total -= cats[kClass_ep1].total;
        overall.failed -= cats[kClass_ep1].failed;
    }

    std::string out = "{\"ok\": true, " + base + ", \"dlc_ep1\": " + (dlc ? "true" : "false") +
                      ", \"overall\": " + BucketJson(overall) + ", \"categories\": {";
    for (int c = 0; c < kCategories; ++c)
        out += std::string(c ? ", " : "") + "\"" + kCategoryNames[c] + "\": " + BucketJson(cats[c]);
    out += "}, \"unclassified\": [], \"journal_entries\": " + std::to_string(journal.entries.size()) +
           ", \"catalogue_quests\": " + std::to_string(rows) +
           ", \"missing_from_save\": " + std::to_string(rows - inCatalogue) + "}";
    return out;
}

}  // namespace ctsave
