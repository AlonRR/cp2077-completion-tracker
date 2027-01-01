module CompletionTracker

import RedFileSystem.*
import RedData.Json.*

// Reads and writes the per-save sidecars, one JSON shape for both writers: the scanner (tracker/scan.py, docs/scanner.md)
// and this mod's WriteSaveSidecar. Files live only in the RedFileSystem storage "CompletionTracker" (r6/storages/...);
// the saves folder is never touched. A service (it lives through the main menu, where the load screen runs); the storage
// is taken once here because RedFileSystem allows one GetStorage per name.

public class CTSidecar {
  public let ok: Bool;
  public let error: String;  // when not ok: the scanner's or the plugin's reason
  public let figures: ref<CTFigures>;
  // the key block (scanner.md): what a load-screen row can be matched on
  public let internalName: String;
  public let saveType: String;
  public let timestamp: Int64;
  public let playthroughID: String;
  public let playTime: Int64;
  // a read made by the RED4ext plugin (not a sidecar file): the row it was read for (SidecarStore.RowKey) and that row's
  // save-write time, so a save that changed on disk since is read again; empty for a sidecar
  public let scanKey: String;
  public let scanStamp: Int64;
  public let rules: Int32;  // the counting rules the figures were made under (CountRules); 0 in a file from before 1.3.0
  public let switches: String;  // the count settings the figures were made under (CTPlugin.Switches)
}

public class SidecarStore extends ScriptableService {
  private let m_storage: ref<FileSystemStorage>;
  private let m_entries: array<ref<CTSidecar>>;
  private let m_loaded: Bool;
  private let m_countedUnder: String;  // the count settings (CTPlugin.Switches) the kept figures were made under
  private let m_showOnLoadScreen: Bool = true;
  private let m_panel: wref<CTDetailsView>;
  private let m_requests: wref<inkISystemRequestsHandler>;
  // the plugin (Plugin.reds): one scan in flight, for the row last shown; rows tried this menu open are not asked again
  private let m_menu: wref<LoadGameMenuGameController>;
  private let m_ticket: Int32;
  private let m_pendingKey: String;
  private let m_pendingMeta: ref<SaveMetadataInfo>;
  private let m_scanSwitches: String;  // the count switches the plugin's kept reads were made under (SetScanSwitches)
  private let m_pendingRow: wref<LoadListItem>;  // the row whose scan is in flight: its "Completion" text follows the result
  // the highlighted row that wants a read, until it has rested long enough (Poll counts m_settle ticks since the last move)
  private let m_wantKey: String;
  private let m_wantMeta: ref<SaveMetadataInfo>;
  private let m_wantRow: wref<LoadListItem>;
  private let m_settle: Int32;
  private let m_shownKey: String;
  private let m_polls: Int32;
  private let m_polling: Bool;  // one fade chain at most (LoadScreen.reds CTStartPoll / OnCTPoll)
  // D43 diagnostic ring: every step of this side's end of the count, bounded, drained by diag.lua (TakeDiag) into ct_diag.log
  private let m_diag: array<String>;
  private let m_diagOn: Bool;
  private let m_diagSeq: Int32;
  private let m_dumped: Int32;
  // Load-test diagnostics (DiagTick): plain counters, always kept (an integer add each); the lines are built only when
  // diag.lua switched m_diagOn on, which a release never does.
  private let m_openCount: Int32;
  private let m_screenOpen: Bool;
  private let m_chains: Int32;  // fade chains in flight: started at PlayAnimation, ended when its OnFinish arrives
  private let m_chainsStarted: Int32;
  private let m_showCalls: Int32;
  private let m_rowFills: Int32;
  private let m_requestCalls: Int32;
  private let m_takeCalls: Int32;
  private let m_tried: array<String>;
  private let m_triedWhy: array<String>;  // parallel to m_tried: what the panel says for that row

  // Raise it when the same journal gives other figures than before, so stored figures are counted again (D131 (a)).
  // 2: 1.3.0, the ending missions and the life-path openings count as one each.
  private static func CountRules() -> Int32 {
    return 2;
  }

  private cb func OnLoad() {
    this.m_storage = FileSystem.GetStorage("CompletionTracker");
  }

  public static func Get() -> ref<SidecarStore> {
    return GameInstance.GetScriptableServiceContainer().GetService(n"CompletionTracker.SidecarStore") as SidecarStore;
  }

  // Lua switches this on (diag.lua, Diag.ENABLED) and then drains the ring; the lines are kept either way (bounded).
  public func SetDiagEnabled(on: Bool) {
    this.m_diagOn = on;
  }

  public func Diag(text: String) {
    this.m_diagSeq += 1;
    let line = "#" + IntToString(this.m_diagSeq) + " " + text;
    ArrayPush(this.m_diag, line);
    if ArraySize(this.m_diag) > 300 {
      ArrayErase(this.m_diag, 0);
    }
  }

  // D62 (a): the ink layout around a widget, as diagnostic lines: the widget, then each parent up to four levels with all of
  // its children (name, class, desired size, margin left,top,right, horizontal alignment and anchor as numbers).
  public func DumpTree(tag: String, widget: ref<inkWidget>) {
    if !IsDefined(widget) {
      this.Diag(tag + ": no widget");
      return;
    }
    this.Diag(tag + " widget: " + this.WidgetText(widget));
    let parent = widget.GetParentWidget() as inkCompoundWidget;
    let level = 0;
    while IsDefined(parent) && level < 4 {
      this.Diag(tag + " parent " + IntToString(level) + ": " + this.WidgetText(parent) + ", children " +
        IntToString(parent.GetNumChildren()));
      let i = 0;
      while i < parent.GetNumChildren() && i < 12 {
        this.Diag(tag + "   child " + IntToString(i) + ": " + this.WidgetText(parent.GetWidgetByIndex(i)));
        i += 1;
      }
      parent = parent.GetParentWidget() as inkCompoundWidget;
      level += 1;
    }
  }

  private func WidgetText(w: ref<inkWidget>) -> String {
    let size = w.GetDesiredSize();
    let margin = w.GetMargin();
    return NameToString(w.GetName()) + " (" + NameToString(w.GetClassName()) + "), visible " + ToString(w.IsVisible()) + ", " +
      FloatToString(size.X) + " x " + FloatToString(size.Y) + ", margin " + FloatToString(margin.left) + "," +
      FloatToString(margin.top) + "," + FloatToString(margin.right) + ", halign " + IntToString(EnumInt(w.GetHAlign())) +
      ", anchor " + IntToString(EnumInt(w.GetAnchor()));
  }

  // the ink layout dump of a load row, for the first two rows of a run only
  public func CTDumpOnce(row: ref<LoadListItem>) {
    if this.m_dumped < 2 {
      this.m_dumped += 1;
      row.CTDumpStructure();
    }
  }

  public func TakeDiag() -> String {
    let out = "";
    let i = 0;
    while i < ArraySize(this.m_diag) {
      out += (i > 0 ? "\n" : "") + this.m_diag[i];
      i += 1;
    }
    ArrayClear(this.m_diag);
    return out;
  }

  public func DiagChain(delta: Int32) {
    this.m_chains += delta;
    if delta > 0 {
      this.m_chainsStarted += 1;
    }
  }

  public func DiagRow() {
    this.m_rowFills += 1;
  }

  // The Load Game screen opened (true) or closed (false).
  public func DiagScreen(open: Bool) {
    this.m_screenOpen = open;
    if open {
      this.m_openCount += 1;
    }
    if this.m_diagOn {
      this.Diag((open ? "screen open" : "screen close") + " #" + IntToString(this.m_openCount) + ", chains " + IntToString(this.m_chains));
      CTPlugin.DiagNote(open ? "open" : "close", this.m_openCount);
    }
  }

  // Once a second from diag.lua while the diagnostic log is on; a line only while the Load Game screen is open.
  public func DiagTick() {
    if !this.m_diagOn || !this.m_screenOpen {
      return;
    }
    this.Diag("tick open " + IntToString(this.m_openCount) + ", chains live " + IntToString(this.m_chains) + ", chains started " +
      IntToString(this.m_chainsStarted) + ", showfor calls " + IntToString(this.m_showCalls) + ", row fills " +
      IntToString(this.m_rowFills) + ", request calls " + IntToString(this.m_requestCalls) + ", take calls " +
      IntToString(this.m_takeCalls) + ", wanted '" + this.m_wantKey + "', ticket " + IntToString(this.m_ticket) + ", polling " +
      ToString(this.m_polling) + ", entries " + IntToString(ArraySize(this.m_entries)) + ", diag lines kept " + IntToString(ArraySize(this.m_diag)));
    CTPlugin.DiagNote("tick", this.m_openCount);
  }

  public func SetShowOnLoadScreen(show: Bool) {
    this.m_showOnLoadScreen = show;
    this.RefreshPanelVisibility();
  }

  public func ShowOnLoadScreen() -> Bool {
    return this.m_showOnLoadScreen;
  }

  // only a menu controller can reach the requests handler (inkIGameController.GetSystemRequestsHandler); the in-game menu
  // hands it over when a save completes, before Lua's observer of the same event asks for the sidecar
  public func SetRequestsHandler(requests: wref<inkISystemRequestsHandler>) {
    this.m_requests = requests;
  }

  public func SetPanel(panel: wref<CTDetailsView>, menu: wref<LoadGameMenuGameController>) {
    this.m_panel = panel;
    this.m_menu = menu;
    this.RefreshPanelVisibility();
    this.ShowFor(null, null);
  }

  // The menu whose chain may poll: Reload clears m_polling at each open, so an older menu's fade still in flight must not
  // tick the shared state or restart itself beside the new menu's chain.
  public func IsCurrentMenu(menu: ref<LoadGameMenuGameController>) -> Bool {
    return IsDefined(this.m_menu) && this.m_menu == menu;
  }

  private func RefreshPanelVisibility() {
    if IsDefined(this.m_panel) {
      this.m_panel.Root().SetVisible(this.m_showOnLoadScreen);
    }
  }

  // ---- reading: once per menu open, then served from the cache ----

  public func Reload() {
    this.KeepOnlyScans(true);  // the plugin's reads stay for the game session; the sidecar files are read again below
    ArrayClear(this.m_tried);  // a failed row is tried again on the next open
    ArrayClear(this.m_triedWhy);
    this.m_polling = false;  // the old menu's fade chain ended with its panel
    this.m_ticket = 0;
    this.m_pendingKey = "";
    this.m_pendingMeta = null;
    this.m_pendingRow = null;
    this.m_wantKey = "";
    this.m_wantMeta = null;
    this.m_wantRow = null;
    this.m_settle = 0;
    this.m_shownKey = "";
    this.m_polls = 0;
    this.m_loaded = true;
    if !IsDefined(this.m_storage) {
      return;
    }
    // Figures made under older rules or other settings would stand beside new ones as if progress had been lost. With the
    // plugin such a file is set aside and the save is read again once its row rests; without it they are all there is.
    let recount = CTPlugin.Available();
    let switches = CTPlugin.Switches();
    if NotEquals(switches, this.m_countedUnder) {
      this.m_countedUnder = switches;
      this.KeepOnlyScans(false);  // the plugin's reads of this game session were made under the earlier settings
    }
    let files = this.m_storage.GetFiles();
    let i = 0;
    while i < ArraySize(files) && i < 400 {
      let name = files[i].GetFilename();
      if StrEndsWith(name, ".json") {
        let entry = SidecarStore.Parse(files[i].ReadAsJson());
        if IsDefined(entry) && (!recount || this.IsCurrent(entry)) {
          ArrayPush(this.m_entries, entry);
        }
      }
      i += 1;
    }
  }

  private func IsCurrent(entry: ref<CTSidecar>) -> Bool {
    return entry.rules >= SidecarStore.CountRules() && Equals(entry.switches, this.m_countedUnder);
  }

  // Keeps the plugin's reads (scanKey set) or, with scans false, the sidecars only.
  private func KeepOnlyScans(scans: Bool) {
    let kept: array<ref<CTSidecar>>;
    let i = 0;
    while i < ArraySize(this.m_entries) {
      if Equals(NotEquals(this.m_entries[i].scanKey, ""), scans) {
        ArrayPush(kept, this.m_entries[i]);
      }
      i += 1;
    }
    this.m_entries = kept;
  }

  // The count switches (Phantom Liberty, vehicle offers, mod quests) are in the plugin's totals, so its reads are kept only
  // while they stay as they were; a change in the CET overlay drops them and the rows are read again when highlighted.
  public func SetScanSwitches(phantom: Bool, vehicles: Bool, modQuests: Bool) {
    let sig = (phantom ? "1" : "0") + (vehicles ? "1" : "0") + (modQuests ? "1" : "0");
    if NotEquals(this.m_scanSwitches, sig) {
      this.m_scanSwitches = sig;
      this.KeepOnlyScans(false);
    }
  }

  // A read of a save replaces an older read of the same row.
  private func AddScan(entry: ref<CTSidecar>) {
    let i = ArraySize(this.m_entries) - 1;
    while i >= 0 {
      if Equals(this.m_entries[i].scanKey, entry.scanKey) {
        ArrayErase(this.m_entries, i);
      }
      i -= 1;
    }
    ArrayPush(this.m_entries, entry);
  }

  // A plugin read answers only the row it was made for and only while that save is unchanged.
  private static func ScanMatches(e: ref<CTSidecar>, metadata: ref<SaveMetadataInfo>) -> Bool {
    if Equals(e.scanKey, "") {
      return true;
    }
    return Equals(e.scanKey, SidecarStore.RowKey(metadata)) && e.scanStamp == Cast<Int64>(metadata.timestamp);
  }

  public func EnsureLoaded() {
    if !this.m_loaded {
      this.Reload();
    }
  }

  // RedData: the key getters are on JsonObject, so each object is cast from the JsonVariant a read returns
  private static func Parse(json: ref<JsonVariant>) -> ref<CTSidecar> {
    let obj = json as JsonObject;
    if !IsDefined(obj) {
      return null;
    }
    let s = new CTSidecar();
    s.ok = obj.GetKeyBool("ok");
    if !s.ok && obj.HasKey("error") {
      s.error = obj.GetKeyString("error");
    }
    let key = obj.GetKey("key") as JsonObject;
    if !s.ok || !IsDefined(key) {
      return s;
    }
    s.internalName = key.GetKeyString("internalName");
    s.saveType = key.GetKeyString("saveType");
    s.timestamp = key.GetKeyInt64("timestamp");
    s.playthroughID = key.GetKeyString("playthroughID");
    s.playTime = key.GetKeyInt64("playTime");
    if obj.HasKey("count_rules") {
      s.rules = Cast<Int32>(obj.GetKeyInt64("count_rules"));
    }
    if obj.HasKey("switches") {
      s.switches = obj.GetKeyString("switches");
    }
    let f = CTFigures.Create();
    f.dlcEp1 = obj.GetKeyBool("dlc_ep1");
    f.overall = SidecarStore.ParseBucket(obj.GetKey("overall"));
    let cats = obj.GetKey("categories") as JsonObject;
    if !IsDefined(cats) {
      return null;
    }
    // a sidecar written before a category existed (before "mods") has no key for it: that bucket stays empty
    let names = CompletionFormat.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      if cats.HasKey(names[i]) {
        f.cats[i] = SidecarStore.ParseBucket(cats.GetKey(names[i]));
      }
      i += 1;
    }
    s.figures = f;
    return s;
  }

  // The percentage is recomputed from the counts, so the scanner's float and the mod's agree.
  private static func ParseBucket(json: ref<JsonVariant>) -> ref<CTBucket> {
    let b = CTBucket.Empty();
    let obj = json as JsonObject;
    if IsDefined(obj) {
      b.done = Cast<Int32>(obj.GetKeyInt64("done"));
      b.total = Cast<Int32>(obj.GetKeyInt64("total"));
      b.failed = Cast<Int32>(obj.GetKeyInt64("failed"));
      b.pct10 = CompletionFormat.Pct10(b.done, b.total);
    }
    return b;
  }

  // Match order (docs/scanner.md): internalName with saveType, then timestamp, then playTime (with the playthrough).
  public func Lookup(metadata: ref<SaveMetadataInfo>) -> ref<CTSidecar> {
    this.EnsureLoaded();
    if !IsDefined(metadata) {
      return null;
    }
    let type = EnumValueToString("inkSaveType", Cast<Int64>(EnumInt(metadata.saveType)));
    let stamp = Cast<Int64>(metadata.timestamp);
    let played = Cast<Int64>(metadata.playTime);
    let pass = 0;
    while pass < 3 {
      let i = 0;
      while i < ArraySize(this.m_entries) {
        let e = this.m_entries[i];
        if e.ok {
          if Equals(pass, 0) && NotEquals(e.internalName, "") && Equals(e.internalName, metadata.internalName) && Equals(e.saveType, type) {
            return e;
          }
          if Equals(pass, 1) && e.timestamp > 0l && Equals(e.timestamp, stamp) {
            return e;
          }
          if Equals(pass, 2) && e.playTime > 0l && Equals(e.playTime, played) && (Equals(e.playthroughID, "") || Equals(e.playthroughID, metadata.playthroughID)) && SidecarStore.ScanMatches(e, metadata) {
            return e;
          }
        }
        i += 1;
      }
      pass += 1;
    }
    return null;
  }

  // The plugin's cache key for a row: what FindSaveFolder matches on besides the name.
  private static func RowKey(metadata: ref<SaveMetadataInfo>) -> String {
    if !IsDefined(metadata) {
      return "";
    }
    return metadata.playthroughID + "@" + IntToString(Cast<Int32>(Cast<Int64>(metadata.playTime))) + "@" + metadata.internalName;
  }

  // A sidecar first; only on a miss, and only with the plugin installed, the save itself is read (D-C).
  public func ShowFor(metadata: ref<SaveMetadataInfo>, row: wref<LoadListItem>) {
    this.m_showCalls += 1;
    if !IsDefined(this.m_panel) {
      return;
    }
    let key = SidecarStore.RowKey(metadata);
    let found = this.Lookup(metadata);  // may Reload, which clears the scan state: the key is recorded after it
    this.m_shownKey = key;
    if IsDefined(found) {
      this.ClearWant();
      this.m_panel.ShowFigures(found.figures);
      if IsDefined(row) {
        row.CTUpdateRow();
      }
      return;
    }
    if !IsDefined(metadata) {
      this.ClearWant();
      this.m_panel.ShowMessage("Select a save to see its completion");
      return;
    }
    let tried = ArrayFindFirst(this.m_tried, key);
    if tried >= 0 {
      this.ClearWant();
      this.m_panel.ShowMessage(this.m_triedWhy[tried]);
      return;
    }
    if !this.m_showOnLoadScreen {
      this.ClearWant();
      this.m_panel.ShowMessage("No completion figures for this save");
      return;
    }
    if this.m_ticket != 0 && Equals(this.m_pendingKey, key) {
      this.m_panel.ShowReading();  // hover and button state both fire for one move
      return;
    }
    if this.m_ticket != 0 {
      // The highlight moved on from a row still being read: forget that ticket (its result is never taken; the plugin keeps
      // only the newest waiting request, so nothing queues up behind it).
      this.m_ticket = 0;
      this.m_pendingKey = "";
      this.m_pendingMeta = null;
      this.m_pendingRow = null;
    }
    this.m_panel.ShowReading();
    if Equals(this.m_wantKey, key) {
      return;  // the second event of one move (hover and button state): the wait is not restarted
    }
    // No read yet: Poll asks the plugin once this row has stayed highlighted for about 300 ms (4 ticks of 0.1 s, a move
    // landing between two ticks), so scrolling past rows, and opening the list, read nothing but the row that rests.
    this.m_wantKey = key;
    this.m_wantMeta = metadata;
    this.m_wantRow = row;
    this.m_settle = 0;
    if !this.m_polling {
      this.m_polling = IsDefined(this.m_menu) && this.m_menu.CTStartPoll();
    }
  }

  private func ClearWant() {
    this.m_wantKey = "";
    this.m_wantMeta = null;
    this.m_wantRow = null;
    this.m_settle = 0;
  }

  // One step of the single fade chain (LoadScreen.reds OnCTPoll). True: fade and ask again.
  public func PollTick() -> Bool {
    let again = this.Poll();
    if !again {
      this.m_polling = false;
    }
    return again;
  }

  // The chain could not go on (no panel to fade): the next request starts a new one.
  public func StopPolling() {
    this.m_polling = false;
  }

  // Ten times a second while a read is wanted or in flight. True: poll again.
  private func Poll() -> Bool {
    if this.m_ticket == 0 {
      if Equals(this.m_wantKey, "") {
        return false;
      }
      this.m_settle += 1;
      if this.m_settle < 4 {
        return true;  // the highlight has not rested long enough yet
      }
      let meta = this.m_wantMeta;
      let key = this.m_wantKey;
      let row = this.m_wantRow;
      this.ClearWant();
      this.m_requestCalls += 1;
      let ticket = CTPlugin.Request(meta);
      if ticket == 0 {
        if Equals(this.m_shownKey, key) && IsDefined(this.m_panel) {
          this.m_panel.ShowMessage("No completion figures for this save");
        }
        return false;
      }
      this.m_ticket = ticket;
      this.m_pendingKey = key;
      this.m_pendingMeta = meta;
      this.m_pendingRow = row;
      this.m_polls = 0;
      return true;
    }
    this.m_takeCalls += 1;
    let text = CTPlugin.Take(this.m_ticket);
    if Equals(text, "") {
      this.m_polls += 1;
      if this.m_polls > 100 {  // ten seconds: give up on this row for this menu open
        this.FinishScan(null, "the save reader did not answer in 10 s");
        return false;
      }
      return true;
    }
    let entry = SidecarStore.Parse(ParseJson(text));
    if IsDefined(entry) && entry.ok && IsDefined(entry.figures) && IsDefined(this.m_pendingMeta) {
      // matched later by Lookup's play-time pass, like a sidecar the mod wrote; kept across menu opens (Reload) while the
      // save and the count switches stay as they were
      entry.internalName = "";
      entry.timestamp = 0l;
      entry.playthroughID = this.m_pendingMeta.playthroughID;
      entry.playTime = Cast<Int64>(this.m_pendingMeta.playTime);
      entry.scanKey = this.m_pendingKey;
      entry.scanStamp = Cast<Int64>(this.m_pendingMeta.timestamp);
      this.AddScan(entry);
      this.StoreScan(entry);
      this.FinishScan(entry, "");
    } else {
      this.FinishScan(null, IsDefined(entry) && NotEquals(entry.error, "") ? entry.error : "the save could not be read");
    }
    return false;
  }

  // Every save the plugin counted is stored, so its row has a percentage from now on (D132 (a)). The playthrough is known
  // here, and is written so that another playthrough's save of the same second can't match.
  private func StoreScan(entry: ref<CTSidecar>) {
    if !IsDefined(this.m_storage) || entry.playTime <= 0l {
      return;
    }
    let file = this.m_storage.GetFile("save-" + IntToString(Cast<Int32>(entry.playTime)) + ".json");
    if IsDefined(file) {
      file.WriteText(SidecarStore.ToJson(entry.figures, entry.playTime, entry.playthroughID));
    }
  }

  // A failed row is remembered with its reason until the next Reload, and the panel shows the reason under the usual line.
  private func FinishScan(entry: ref<CTSidecar>, error: String) {
    let key = this.m_pendingKey;
    let row = this.m_pendingRow;
    this.m_ticket = 0;
    this.m_pendingKey = "";
    this.m_pendingMeta = null;
    this.m_pendingRow = null;
    if IsDefined(entry) && IsDefined(row) {
      row.CTUpdateRow();
    }
    let text = "";
    if !IsDefined(entry) {
      text = "No completion figures for this save\n(" + error + ")";
      ArrayPush(this.m_tried, key);
      ArrayPush(this.m_triedWhy, text);
    }
    if !IsDefined(this.m_panel) || !Equals(this.m_shownKey, key) {
      return;  // the selection moved on: its own ShowFor already wrote the panel
    }
    if IsDefined(entry) {
      this.m_panel.ShowFigures(entry.figures);
    } else {
      this.m_panel.ShowMessage(text);
    }
  }

  // ---- writing: the save that just completed ----

  // The key is the newest save's play time (the one field the engine hands over without loading it); the load screen
  // matches it in Lookup's third pass. The file name is the play time in seconds, so a re-save overwrites its own file.
  public func WriteForLatestSave(figures: ref<CTFigures>) {
    if !IsDefined(this.m_storage) || !IsDefined(this.m_requests) {
      return;
    }
    let meta = this.m_requests.GetLatestSaveMetadata();
    if !IsDefined(meta) {
      return;
    }
    let played = Cast<Int64>(meta.playTime);
    if played <= 0l {
      return;
    }
    let file = this.m_storage.GetFile("save-" + IntToString(Cast<Int32>(played)) + ".json");
    if IsDefined(file) {
      file.WriteText(SidecarStore.ToJson(figures, played, ""));
      this.m_loaded = false;
    }
  }

  // The scanner's shape (tracker/scan.py): pct is a number with one decimal, null when total is 0.
  private static func ToJson(f: ref<CTFigures>, playTime: Int64, playthroughID: String) -> String {
    let names = CompletionFormat.CategoryNames();
    let cats = "";
    let i = 0;
    while i < ArraySize(names) {
      cats += (i > 0 ? "," : "") + "\"" + names[i] + "\":" + SidecarStore.BucketJson(f.cats[i]);
      i += 1;
    }
    let playthrough = Equals(playthroughID, "") ? "null" : "\"" + playthroughID + "\"";
    let text = "{\"ok\":true,\"scanner_version\":\"mod\",\"catalogue_hash\":null,\"folder\":null,\"count_rules\":" + IntToString(SidecarStore.CountRules()) + ",";
    text += "\"switches\":\"" + CTPlugin.Switches() + "\",";
    text += "\"key\":{\"name\":null,\"internalName\":null,\"timestamp\":null,\"timestampString\":null,\"playthroughID\":" + playthrough + ",\"saveType\":null,";
    text += "\"playTime\":" + IntToString(Cast<Int32>(playTime)) + ",\"level\":null,\"gameVersion\":null},";  // LatestSaveMetadataInfo has no version
    text += "\"dlc_ep1\":" + (f.dlcEp1 ? "true" : "false") + ",\"warnings\":[],";
    text += "\"overall\":" + SidecarStore.BucketJson(f.overall) + ",\"categories\":{" + cats + "}}";
    return text;
  }

  private static func BucketJson(b: ref<CTBucket>) -> String {
    let pct = "null";
    if b.pct10 >= 0 {
      pct = IntToString(b.pct10 / 10) + "." + IntToString(b.pct10 % 10);
    }
    return "{\"done\":" + IntToString(b.done) + ",\"total\":" + IntToString(b.total) + ",\"failed\":" + IntToString(b.failed) + ",\"pct\":" + pct + "}";
  }
}

// A save completed in game: hand the requests handler to the store first (CompletionSystem.WriteSaveSidecar needs it).
// Signature as in the 2.5 scripts (inGameMenuGameController.script).
@wrapMethod(gameuiInGameMenuGameController)
protected cb func OnSavingComplete(success: Bool, locks: array<gameSaveLock>) -> Bool {
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.SetRequestsHandler(this.GetSystemRequestsHandler());
  }
  return wrappedMethod(success, locks);
}
