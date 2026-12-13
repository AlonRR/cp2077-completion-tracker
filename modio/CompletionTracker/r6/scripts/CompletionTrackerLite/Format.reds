// Plain data and pure text functions (the Nexus edition's Format.reds, cut down). A percentage travels as "pct times ten"
// (625 is 62.5 %), -1 meaning nothing to show.

public class CTLBucket {
  public let done: Int32;
  public let total: Int32;
  public let failed: Int32;
}

// One count: the overall line and the categories in the order of CTLCount.CategoryNames().
public class CTLFigures {
  public let overall: ref<CTLBucket>;
  public let cats: array<ref<CTLBucket>>;

  public static func Create() -> ref<CTLFigures> {
    let f = new CTLFigures();
    f.overall = new CTLBucket();
    let names = CTLCount.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      ArrayPush(f.cats, new CTLBucket());
      i += 1;
    }
    return f;
  }
}

public abstract class CTLFormat {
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

  // done/total as pct times ten, rounded half up; -1 when total is 0.
  public static func Pct10(b: ref<CTLBucket>) -> Int32 {
    if b.total <= 0 { return -1; }
    return (b.done * 1000 + b.total / 2) / b.total;
  }

  // 625 -> "62.5%", 1000 -> "100.0%", 5 -> "0.5%", -1 -> nothing.
  public static func PercentText(pct10: Int32) -> String {
    if pct10 < 0 { return ""; }
    return IntToString(pct10 / 10) + "." + IntToString(pct10 % 10) + "%";
  }

  // "26/46"
  public static func CountText(b: ref<CTLBucket>) -> String {
    return IntToString(b.done) + "/" + IntToString(b.total);
  }

  // "82 of 351" and, when some are failed, "82 of 351 (3 failed)".
  public static func OfText(b: ref<CTLBucket>) -> String {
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
}
