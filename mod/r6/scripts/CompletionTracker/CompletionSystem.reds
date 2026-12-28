module CompletionTracker

// The object the CET Lua side calls (docs/bridge.md). Lua counts and pushes; this holds the figures, redraws the journal's
// completion tab, and writes the per-save sidecar. Call order: SetSettings, SetCurrent, SetCategory once per category, Commit.

public class CompletionSystem extends ScriptableSystem {
  private let m_showInJournal: Bool = true;
  private let m_showOnLoadScreen: Bool = true;
  private let m_countPhantomLiberty: Bool = true;
  private let m_countModQuests: Bool = false;
  private let m_pending: ref<CTFigures>;
  private let m_committed: ref<CTFigures>;
  private let m_hasCommitted: Bool;
  private let m_refreshRequested: Bool;
  private let m_journal: wref<questLogGameController>;

  private func OnAttach() -> Void {
    this.m_pending = CTFigures.Create();
    this.m_committed = CTFigures.Create();
  }

  public static func Get(game: GameInstance) -> ref<CompletionSystem> {
    return GameInstance.GetScriptableSystemsContainer(game).Get(n"CompletionTracker.CompletionSystem") as CompletionSystem;
  }

  // ---- called from Lua (docs/bridge.md) ----

  // D43: a line for the diagnostic ring (SidecarStore.Diag), which Lua drains into ct_diag.log
  public func Say(text: String) {
    let store = SidecarStore.Get();
    if IsDefined(store) {
      store.Diag(text);
    }
  }

  public func SetSettings(showInJournal: Bool, showOnLoadScreen: Bool, countPhantomLiberty: Bool, countModQuests: Bool, countVehicleOffers: Bool) {
    this.m_showInJournal = showInJournal;
    this.m_showOnLoadScreen = showOnLoadScreen;
    this.m_countPhantomLiberty = countPhantomLiberty;
    this.m_countModQuests = countModQuests;
    let store = SidecarStore.Get();
    if IsDefined(store) {
      store.SetShowOnLoadScreen(showOnLoadScreen);
      store.SetScanSwitches(countPhantomLiberty, countVehicleOffers, countModQuests);
    }
  }

  public func SetCurrent(overallDone: Int32, overallTotal: Int32, overallFailed: Int32, pctTimes10: Int32) {
    this.m_pending.overall = CompletionSystem.Bucket(overallDone, overallTotal, overallFailed, pctTimes10);
    this.Say("SetCurrent received " + IntToString(overallDone) + "/" + IntToString(overallTotal) + " failed " + IntToString(overallFailed));
  }

  public func SetCategory(name: String, done: Int32, total: Int32, failed: Int32, pctTimes10: Int32) {
    let names = CompletionFormat.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      if Equals(names[i], name) {
        this.m_pending.cats[i] = CompletionSystem.Bucket(done, total, failed, pctTimes10);
      }
      i += 1;
    }
  }

  // The category's missions as comma-separated journal hashes (docs/bridge.md); the names are read from the journal when shown.
  public func SetMissions(name: String, open: String, finished: String, failed: String) {
    let names = CompletionFormat.CategoryNames();
    let i = ArrayFindFirst(names, name);
    if i < 0 {
      return;
    }
    let m = new CTMissions();
    m.open = CompletionSystem.Hashes(open);
    m.finished = CompletionSystem.Hashes(finished);
    m.failed = CompletionSystem.Hashes(failed);
    this.m_pending.missions[i] = m;
  }

  private static func Hashes(list: String) -> array<Int32> {
    let out: array<Int32>;
    let parts = StrSplit(list, ",");
    let i = 0;
    while i < ArraySize(parts) {
      if StrLen(parts[i]) > 0 {
        ArrayPush(out, StringToInt(parts[i]));
      }
      i += 1;
    }
    return out;
  }

  public func Commit() {
    this.m_pending.dlcEp1 = this.m_pending.cats[5].total > 0;
    this.m_committed = this.m_pending;
    this.m_pending = CTFigures.Create();
    this.m_hasCommitted = true;
    this.Say("Commit received: overall pct10 " + IntToString(this.m_committed.overall.pct10) + ", journal attached " + ToString(IsDefined(this.m_journal)));
    this.UpdateJournal();
  }

  // Writes the sidecar of the save that just completed, from the last committed figures.
  public func WriteSaveSidecar() {
    let store = SidecarStore.Get();
    if !this.m_hasCommitted || !IsDefined(store) {
      return;
    }
    store.WriteForLatestSave(this.m_committed);
  }

  // Read-and-clear: one journal open gives one count.
  public func TakeRefreshRequest() -> Bool {
    let was = this.m_refreshRequested;
    this.m_refreshRequested = false;
    if was {
      this.Say("TakeRefreshRequest returned true");
    }
    return was;
  }

  // ---- called from the redscript hooks ----

  public func RequestRefresh() {
    this.m_refreshRequested = true;
    this.Say("RequestRefresh called");
  }

  public func ShowInJournal() -> Bool {
    return this.m_showInJournal;
  }

  public func HasCommitted() -> Bool {
    return this.m_hasCommitted;
  }

  public func Committed() -> ref<CTFigures> {
    return this.m_committed;
  }

  // The open journal screen registers itself, and is told to redraw its tab whenever the figures change.
  public func AttachJournal(journal: wref<questLogGameController>) {
    this.m_journal = journal;
    this.Say("journal attached, committed " + ToString(this.m_hasCommitted));
    this.UpdateJournal();
  }

  public func UpdateJournal() {
    if IsDefined(this.m_journal) {
      this.m_journal.CTRefresh();
    }
  }

  private static func Bucket(done: Int32, total: Int32, failed: Int32, pct10: Int32) -> ref<CTBucket> {
    let b = CTBucket.Empty();
    b.done = done;
    b.total = total;
    b.failed = failed;
    b.pct10 = pct10;
    return b;
  }
}
