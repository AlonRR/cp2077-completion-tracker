module CompletionTracker

// Plain data and pure text functions: nothing here touches the game, so the output is easy to check by eye.
// A percentage travels as "pct times ten" (625 is 62.5 %), -1 meaning nothing to show (docs/bridge.md).

public class CTBucket {
  public let done: Int32;
  public let total: Int32;
  public let failed: Int32;
  public let pct10: Int32;

  // the only way a bucket is made: a field initialiser must be a literal, so -1 is set here
  public static func Empty() -> ref<CTBucket> {
    let b = new CTBucket();
    b.pct10 = -1;
    return b;
  }
}

// One count: the overall line and the categories in the fixed order of CompletionFormat.CategoryNames().
public class CTFigures {
  public let overall: ref<CTBucket>;
  public let cats: array<ref<CTBucket>>;
  public let dlcEp1: Bool;

  public static func Create() -> ref<CTFigures> {
    let f = new CTFigures();
    f.overall = CTBucket.Empty();
    let names = CompletionFormat.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      ArrayPush(f.cats, CTBucket.Empty());
      i += 1;
    }
    return f;
  }
}

public abstract class CompletionFormat {
  public static func CategoryNames() -> array<String> {
    return ["main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"];
  }

  public static func CategoryLabel(name: String) -> String {
    if Equals(name, "main") { return "Main"; }
    if Equals(name, "side") { return "Side"; }
    if Equals(name, "gigs") { return "Gigs"; }
    if Equals(name, "ncpd") { return "NCPD"; }
    if Equals(name, "cyberpsycho") { return "Cyberpsychos"; }
    if Equals(name, "ep1") { return "Phantom Liberty"; }
    if Equals(name, "mods") { return "Mods"; }
    return "Other";
  }

  // 625 -> "62.5%", 1000 -> "100.0%", 5 -> "0.5%", -1 -> nothing (never a dash: D35).
  public static func PercentText(pct10: Int32) -> String {
    if pct10 < 0 { return ""; }
    return IntToString(pct10 / 10) + "." + IntToString(pct10 % 10) + "%";
  }

  // The value on a load-save row (D35): the percentage, or nothing when the save has no figures.
  public static func RowValueText(hasFigures: Bool, pct10: Int32) -> String {
    if !hasFigures { return ""; }
    return CompletionFormat.PercentText(pct10);
  }

  // "26/46"
  public static func CountText(b: ref<CTBucket>) -> String {
    return IntToString(b.done) + "/" + IntToString(b.total);
  }

  // "82 of 351" and, when some are failed, "82 of 351 (3 failed)".
  public static func OfText(b: ref<CTBucket>) -> String {
    let text = IntToString(b.done) + " of " + IntToString(b.total);
    if b.failed > 0 {
      text += " (" + IntToString(b.failed) + " failed)";
    }
    return text;
  }

  // The bar's fill as 0.0 to 1.0 of its track.
  public static func BarFraction(pct10: Int32) -> Float {
    if pct10 <= 0 { return 0.0; }
    if pct10 >= 1000 { return 1.0; }
    return Cast<Float>(pct10) / 1000.0;
  }

  // "Completion 52.7%  ·  Main 14/27 · Side 30/50 · Gigs 20/40"; categories with nothing to count are left out.
  // Every category with quests is shown, Other included, so the parts add up to the total (D14 (a)). Mods are shown only
  // when they are in the total (includeMods, D15); the details panel always shows them.
  public static func JournalLine(figures: ref<CTFigures>, includeMods: Bool) -> String {
    let text = "Completion " + CompletionFormat.PercentText(figures.overall.pct10);
    let names = CompletionFormat.CategoryNames();
    let shown = 0;
    let i = 0;
    while i < ArraySize(names) {
      let b = figures.cats[i];
      if b.total > 0 && (includeMods || NotEquals(names[i], "mods")) {
        text += Equals(shown, 0) ? "  ·  " : " · ";
        text += CompletionFormat.CategoryLabel(names[i]) + " " + IntToString(b.done) + "/" + IntToString(b.total);
        shown += 1;
      }
      i += 1;
    }
    return text;
  }

  // done/total as pct times ten, rounded half up; -1 when total is 0 (sidecars carry counts, so both writers read alike).
  public static func Pct10(done: Int32, total: Int32) -> Int32 {
    if total <= 0 { return -1; }
    return (done * 1000 + total / 2) / total;
  }
}
