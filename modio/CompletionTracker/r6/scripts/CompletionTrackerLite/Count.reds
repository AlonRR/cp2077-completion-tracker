// Counting from the loaded save's journal, in script only. The rules are those of the Nexus edition's count.lua (docs/counting.md),
// in the same order; what cannot be ported is listed in docs/research/modio-spike.md. Fixed settings: no file to read them from.

public abstract class CTLCount {
  // "mods" last, as count.lua's CATEGORIES.
  public static func CategoryNames() -> array<String> {
    return ["main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"];
  }

  // count.lua's defaults: the 36 vehicle offers and the mods' quests stay out of the overall total.
  public static func CountVehicleOffers() -> Bool { return false; }
  public static func CountModQuests() -> Bool { return false; }

  // index in CategoryNames()
  private static func Ep1() -> Int32 { return 5; }
  private static func Other() -> Int32 { return 6; }
  private static func Mods() -> Int32 { return 7; }

  // The container entries that are not quests. s is the path with a leading "ep1/" removed.
  public static func IsExcluded(s: String) -> Bool {
    if StrBeginsWith(s, "quests/game_version_tracking/") { return true; }
    if StrBeginsWith(s, "quests/templates/") { return true; }
    if StrContains(s, "generic_sts_quest") { return true; }
    if StrBeginsWith(s, "quests/meta/") { return true; }
    if StrBeginsWith(s, "quests/street_stories/") && StrEndsWith(s, "_reward") { return true; }
    if Equals(s, "quests/sandbox_activities/courier_test") { return true; }
    if StrBeginsWith(s, "quests/street_stories/e3_vm_hack_v2/") { return true; }
    return false;
  }

  // "quests/street_stories/<district>/<giver>/sts_*": a "/sts_" below the folder, at any depth.
  private static func IsGig(path: String) -> Bool {
    let head = "quests/street_stories/";
    if !StrBeginsWith(path, head) { return false; }
    let rest = StrMid(path, StrLen(head));
    return StrFindFirst(rest, "/sts_") >= 1;
  }

  // The category index of a quest path (no leading "/"), or -1 when the quest is not counted. count.lua's classify().
  public static func Classify(path: String, ep1Flag: Bool) -> Int32 {
    let s = path;
    if StrBeginsWith(path, "ep1/") {
      s = StrMid(path, 4);
    }
    if CTLCount.IsExcluded(s) { return -1; }
    if !CTLCount.CountVehicleOffers() && StrBeginsWith(s, "quests/vehicle_metaquest") { return -1; }
    if !CTLVanilla.IsVanilla(path) { return CTLCount.Mods(); }
    if StrBeginsWith(path, "ep1/") || ep1Flag { return CTLCount.Ep1(); }
    if StrBeginsWith(path, "quests/main_quest/") { return 0; }
    if Equals(path, "quests/side_quest/sq032_tapeworm") { return 0; }
    if StrBeginsWith(path, "quests/side_quest/") { return 1; }
    if StrBeginsWith(path, "quests/minor_quest/mq") { return 1; }
    if StrBeginsWith(path, "quests/minor_quest/ma_") { return 4; }
    if CTLCount.IsGig(path) { return 2; }
    if StrBeginsWith(path, "quests/minor_activities/") { return 3; }
    if StrBeginsWith(path, "quests/minor_quest/mws_") { return CTLCount.Other(); }
    if StrBeginsWith(path, "quests/minor_quest/ue_") { return CTLCount.Other(); }
    if StrBeginsWith(path, "quests/minor_quest/") { return 1; }
    if StrBeginsWith(path, "quests/vehicle_metaquest") { return CTLCount.Other(); }
    if StrBeginsWith(path, "quests/apartment") { return CTLCount.Other(); }
    return CTLCount.Other();
  }

  private static func Add(b: ref<CTLBucket>, done: Bool, failed: Bool) {
    b.total += 1;
    if done { b.done += 1; }
    if failed { b.failed += 1; }
  }

  // Walks the journal's two quest folders ("quests", "ep1/quests") and counts every quest the journal lists, whatever its state.
  // One pass, in one frame (a few hundred entries): there is no frame-by-frame update to spread it over here.
  public static func Run(journal: ref<JournalManager>) -> ref<CTLFigures> {
    let f = CTLFigures.Create();
    if !IsDefined(journal) {
      return f;
    }
    let filter: JournalRequestStateFilter;
    filter.inactive = true;
    filter.active = true;
    filter.succeeded = true;
    filter.failed = true;
    let entries: array<wref<JournalEntry>>;
    let paths: array<String>;
    let roots = ["ep1/quests", "quests"];
    let r = 0;
    while r < ArraySize(roots) {
      let root = journal.GetEntryByString(roots[r], "gameJournalPrimaryFolderEntry");
      if !IsDefined(root) {
        root = journal.GetEntryByString(roots[r], "gameJournalFolderEntry");
      }
      if IsDefined(root) {
        ArrayPush(entries, root);
        ArrayPush(paths, roots[r]);
      }
      r += 1;
    }
    let steps = 0;
    while ArraySize(entries) > 0 && steps < 50000 {
      steps += 1;
      let entry = ArrayPop(entries);
      let path = ArrayPop(paths);
      let quest = entry as JournalQuest;
      if IsDefined(quest) {
        let state = journal.GetEntryState(entry);
        if !Equals(state, gameJournalEntryState.Undefined) {
          let cat = CTLCount.Classify(path, journal.IsEp1Entry(entry));
          if cat >= 0 {
            let done = Equals(state, gameJournalEntryState.Succeeded) || Equals(state, gameJournalEntryState.Failed);
            let failed = Equals(state, gameJournalEntryState.Failed);
            CTLCount.Add(f.cats[cat], done, failed);
            if cat != CTLCount.Mods() || CTLCount.CountModQuests() {
              CTLCount.Add(f.overall, done, failed);
            }
          }
        }
      } else {
        // a folder (JournalFolderEntry is not a script type here, so anything that is not a quest is asked for its children)
        let kids: array<wref<JournalEntry>>;
        journal.GetChildren(entry, filter, kids);
        let k = 0;
        while k < ArraySize(kids) {
          ArrayPush(entries, kids[k]);
          ArrayPush(paths, path + "/" + kids[k].GetId());
          k += 1;
        }
      }
    }
    return f;
  }
}
