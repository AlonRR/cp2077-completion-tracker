module CompletionTracker

// D36 (12 Dec 2026): the completion panel, built from the game's own look. Every colour is bound to the game's theme
// (main_colors.inkstyle, as the game's save-group header binds its frame), never a fixed colour. All widgets sit at fixed
// positions in one canvas (anchor top-left plus margin), so no container's layout rules are guessed. Lua counts; this
// only draws what it is handed. Used by the load screen (LoadScreen.reds) and by the journal's completion tab (JournalTab.reds).

public abstract class CTStyle {
  // Bind the widget's tint to a theme colour (the syntax Codeware's own widgets and loadGameMenu.script use).
  public static func Theme(w: ref<inkWidget>, colour: CName) {
    w.SetStyle(r"base\\gameplay\\gui\\common\\main_colors.inkstyle");
    w.BindProperty(n"tintColor", colour);
  }

  public static func Place(w: ref<inkWidget>, x: Float, y: Float, width: Float, height: Float) {
    w.SetMargin(new inkMargin(x, y, 0.0, 0.0));
    w.SetSize(new Vector2(width, height));
  }

  // Give a widget the margin, anchor and alignment of another, so it sits where that one sits.
  public static func CopyPlacement(from: ref<inkWidget>, to: ref<inkWidget>) {
    to.SetAnchor(from.GetAnchor());
    to.SetAnchorPoint(from.GetAnchorPoint());
    to.SetHAlign(from.GetHAlign());
    to.SetVAlign(from.GetVAlign());
    to.SetMargin(from.GetMargin());
  }

  public static func Rect(parent: ref<inkCompoundWidget>, name: CName, colour: CName, opacity: Float) -> ref<inkRectangle> {
    let r = new inkRectangle();
    r.SetName(name);
    r.SetAnchor(inkEAnchor.TopLeft);
    r.SetOpacity(opacity);
    CTStyle.Theme(r, colour);
    r.Reparent(parent);
    return r;
  }

  public static func Label(parent: ref<inkCompoundWidget>, name: CName, size: Int32, colour: CName, align: textHorizontalAlignment) -> ref<inkText> {
    let t = new inkText();
    t.SetName(name);
    t.SetFontFamily("base\\gameplay\\gui\\fonts\\raj\\raj.inkfontfamily");
    t.SetFontStyle(n"Medium");
    t.SetFontSize(size);
    t.SetAnchor(inkEAnchor.TopLeft);
    t.SetHorizontalAlignment(align);
    t.SetInteractive(false);
    CTStyle.Theme(t, colour);
    t.Reparent(parent);
    return t;
  }
}

public class CTDetailsView {
  private let m_root: ref<inkCanvas>;
  private let m_fill: wref<inkRectangle>;
  private let m_top: wref<inkRectangle>;
  private let m_bottom: wref<inkRectangle>;
  private let m_left: wref<inkRectangle>;
  private let m_right: wref<inkRectangle>;
  private let m_title: wref<inkText>;
  private let m_pct: wref<inkText>;
  private let m_of: wref<inkText>;
  private let m_message: wref<inkText>;
  private let m_labels: array<wref<inkText>>;
  private let m_counts: array<wref<inkText>>;
  private let m_pcts: array<wref<inkText>>;
  private let m_fails: array<wref<inkText>>;
  private let m_barBgs: array<wref<inkRectangle>>;
  private let m_bars: array<wref<inkRectangle>>;
  private let m_width: Float;

  public static func Create(width: Float) -> ref<CTDetailsView> {
    let view = new CTDetailsView();
    view.Init(width);
    return view;
  }

  public func Root() -> ref<inkCanvas> {
    return this.m_root;
  }

  private func Init(width: Float) {
    this.m_width = width;
    let root = new inkCanvas();
    root.SetName(n"ctDetails");
    this.m_root = root;
    this.m_fill = CTStyle.Rect(root, n"fill", n"MainColors.FaintBlue", 1.0);
    this.m_top = CTStyle.Rect(root, n"edgeTop", n"MainColors.Blue", 1.0);
    this.m_bottom = CTStyle.Rect(root, n"edgeBottom", n"MainColors.Blue", 1.0);
    this.m_left = CTStyle.Rect(root, n"edgeLeft", n"MainColors.Blue", 1.0);
    this.m_right = CTStyle.Rect(root, n"edgeRight", n"MainColors.Blue", 1.0);
    this.m_title = CTStyle.Label(root, n"title", 30, n"MainColors.Red", textHorizontalAlignment.Left);
    this.m_title.SetLetterCase(textLetterCase.UpperCase);
    this.m_pct = CTStyle.Label(root, n"pct", 64, n"MainColors.Blue", textHorizontalAlignment.Left);
    this.m_of = CTStyle.Label(root, n"of", 22, n"MainColors.MildBlue", textHorizontalAlignment.Right);
    this.m_message = CTStyle.Label(root, n"message", 26, n"MainColors.Blue", textHorizontalAlignment.Left);
    this.m_message.SetOverflowPolicy(textOverflowPolicy.AdjustToSize);
    let names = CompletionFormat.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      ArrayPush(this.m_barBgs, CTStyle.Rect(root, n"barBg", n"MainColors.MildBlue", 0.35));
      ArrayPush(this.m_bars, CTStyle.Rect(root, n"bar", n"MainColors.Blue", 1.0));
      ArrayPush(this.m_labels, CTStyle.Label(root, n"label", 28, n"MainColors.Blue", textHorizontalAlignment.Left));
      ArrayPush(this.m_counts, CTStyle.Label(root, n"count", 28, n"MainColors.MildBlue", textHorizontalAlignment.Right));
      ArrayPush(this.m_pcts, CTStyle.Label(root, n"rowPct", 28, n"MainColors.Blue", textHorizontalAlignment.Right));
      ArrayPush(this.m_fails, CTStyle.Label(root, n"failed", 18, n"MainColors.Red", textHorizontalAlignment.Right));
      i += 1;
    }
    this.ShowMessage("");
  }

  // ---- what it shows ----

  // Overall: title, the % large with "x of y (n failed)" beside it, then one row per category with quests.
  public func ShowFigures(f: ref<CTFigures>) {
    this.SetHeader("COMPLETION", f.overall);
    this.m_message.SetVisible(false);
    let names = CompletionFormat.CategoryNames();
    let shown = 0;
    let i = 0;
    while i < ArraySize(names) {
      let b = f.cats[i];
      if b.total > 0 {
        let y = 170.0 + Cast<Float>(shown) * 66.0;
        this.SetRow(shown, y, true);
        this.m_labels[shown].SetText(CompletionFormat.CategoryLabel(names[i]));
        this.m_counts[shown].SetText(CompletionFormat.CountText(b));
        this.m_pcts[shown].SetText(CompletionFormat.PercentText(b.pct10));
        this.m_fails[shown].SetText(b.failed > 0 ? IntToString(b.failed) + " failed" : "");
        this.m_fails[shown].SetVisible(b.failed > 0);
        this.SetBar(shown, y + 40.0, b.pct10);
        shown += 1;
      }
      i += 1;
    }
    this.HideRowsFrom(shown);
    this.SetHeight(170.0 + Cast<Float>(shown) * 66.0 + 20.0);
  }

  // One category (D37): its name, %, x of y with failed, and one bar.
  public func ShowCategory(f: ref<CTFigures>, index: Int32) {
    let names = CompletionFormat.CategoryNames();
    if index < 0 || index >= ArraySize(names) {
      this.ShowFigures(f);
      return;
    }
    let b = f.cats[index];
    this.SetHeader(CompletionFormat.CategoryLabel(names[index]), b);
    this.m_message.SetVisible(false);
    this.HideRowsFrom(0);
    this.SetBar(0, 180.0, b.pct10);
    this.SetHeight(210.0);
  }

  // "Reading this save..." and the reasons a save has no figures.
  public func ShowMessage(text: String) {
    this.m_title.SetText("COMPLETION");
    this.m_title.SetVisible(true);
    this.m_pct.SetVisible(false);
    this.m_of.SetVisible(false);
    this.HideRowsFrom(0);
    CTStyle.Place(this.m_title, 24.0, 20.0, this.m_width - 48.0, 40.0);
    this.m_message.SetText(text);
    this.m_message.SetVisible(true);
    CTStyle.Place(this.m_message, 24.0, 70.0, this.m_width - 48.0, 110.0);
    this.SetHeight(200.0);
  }

  // ---- layout ----

  private func SetHeader(title: String, b: ref<CTBucket>) {
    this.m_title.SetText(title);
    this.m_title.SetVisible(true);
    CTStyle.Place(this.m_title, 24.0, 20.0, this.m_width - 48.0, 40.0);
    this.m_pct.SetText(CompletionFormat.PercentText(b.pct10));
    this.m_pct.SetVisible(true);
    CTStyle.Place(this.m_pct, 24.0, 62.0, this.m_width - 48.0 - 230.0, 90.0);
    this.m_of.SetText(CompletionFormat.OfText(b));
    this.m_of.SetVisible(true);
    CTStyle.Place(this.m_of, this.m_width - 24.0 - 230.0, 100.0, 230.0, 30.0);
  }

  private func SetRow(slot: Int32, y: Float, text: Bool) {
    let w = this.m_width;
    this.m_labels[slot].SetVisible(text);
    this.m_counts[slot].SetVisible(text);
    this.m_pcts[slot].SetVisible(text);
    CTStyle.Place(this.m_labels[slot], 24.0, y, 150.0, 34.0);
    CTStyle.Place(this.m_counts[slot], 174.0, y, 110.0, 34.0);
    CTStyle.Place(this.m_pcts[slot], 290.0, y, w - 24.0 - 290.0, 34.0);
    CTStyle.Place(this.m_fails[slot], 24.0, y + 46.0, w - 48.0, 20.0);
  }

  private func SetBar(slot: Int32, y: Float, pct10: Int32) {
    let track = this.m_width - 48.0;
    this.m_barBgs[slot].SetVisible(true);
    this.m_bars[slot].SetVisible(true);
    CTStyle.Place(this.m_barBgs[slot], 24.0, y, track, 4.0);
    CTStyle.Place(this.m_bars[slot], 24.0, y, track * CompletionFormat.BarFraction(pct10), 4.0);
  }

  private func HideRowsFrom(first: Int32) {
    let i = first;
    while i < ArraySize(this.m_labels) {
      this.m_labels[i].SetVisible(false);
      this.m_counts[i].SetVisible(false);
      this.m_pcts[i].SetVisible(false);
      this.m_fails[i].SetVisible(false);
      this.m_barBgs[i].SetVisible(false);
      this.m_bars[i].SetVisible(false);
      i += 1;
    }
  }

  // The frame is four thin rectangles, so the panel grows and shrinks with its rows.
  private func SetHeight(h: Float) {
    let w = this.m_width;
    this.m_root.SetSize(new Vector2(w, h));
    CTStyle.Place(this.m_fill, 0.0, 0.0, w, h);
    CTStyle.Place(this.m_top, 0.0, 0.0, w, 2.0);
    CTStyle.Place(this.m_bottom, 0.0, h - 2.0, w, 2.0);
    CTStyle.Place(this.m_left, 0.0, 0.0, 2.0, h);
    CTStyle.Place(this.m_right, w - 2.0, 0.0, 2.0, h);
  }
}
