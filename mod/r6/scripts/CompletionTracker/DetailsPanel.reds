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

  // By the right edge, `right` units in from the parent's right side. Text alignment inside a widget placed by its left edge
  // did nothing (the 1.1.0 shots: right-aligned counts started at the column's left edge), so a right-aligned label is
  // anchored top-right with its pivot on its own right edge, as LoadScreen.reds places the panel itself.
  public static func PlaceRight(w: ref<inkWidget>, right: Float, y: Float, width: Float, height: Float) {
    w.SetAnchor(inkEAnchor.TopRight);
    w.SetAnchorPoint(new Vector2(1.0, 0.0));
    w.SetMargin(new inkMargin(0.0, y, right, 0.0));
    w.SetSize(new Vector2(width, height));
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

  // An image from the game's own files, centred in its parent.
  public static func Image(parent: ref<inkCompoundWidget>, atlas: ResRef, part: CName, colour: CName, side: Float, opacity: Float) -> ref<inkImage> {
    let w = new inkImage();
    w.SetName(part);
    w.SetAtlasResource(atlas);
    w.SetTexturePart(part);
    w.SetAnchor(inkEAnchor.Centered);
    w.SetAnchorPoint(new Vector2(0.5, 0.5));
    w.SetRenderTransformPivot(new Vector2(0.5, 0.5));
    w.SetSize(new Vector2(side, side));
    w.SetOpacity(opacity);
    w.SetInteractive(false);
    CTStyle.Theme(w, colour);
    w.Reparent(parent);
    return w;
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
  private let m_icon: wref<inkCanvas>;  // the loading icon (BuildIcon), shown only while a save is read
  private let m_ring: wref<inkImage>;
  private let m_spin: ref<inkAnimProxy>;
  private let m_labels: array<wref<inkText>>;
  private let m_counts: array<wref<inkText>>;
  private let m_pcts: array<wref<inkText>>;
  private let m_fails: array<wref<inkText>>;
  private let m_barBgs: array<wref<inkRectangle>>;
  private let m_bars: array<wref<inkRectangle>>;
  private let m_width: Float;
  private let m_row: Float;  // the row text size; every other size and offset follows from it and the big % size
  private let m_big: Float;

  // width in ink units (the screen is 3840 wide), rowSize the font size of a category row, bigSize that of the overall %.
  public static func Create(width: Float, rowSize: Int32, bigSize: Int32) -> ref<CTDetailsView> {
    let view = new CTDetailsView();
    view.Init(width, rowSize, bigSize);
    return view;
  }

  public func Root() -> ref<inkCanvas> {
    return this.m_root;
  }

  private func Init(width: Float, rowSize: Int32, bigSize: Int32) {
    this.m_width = width;
    this.m_row = Cast<Float>(rowSize);
    this.m_big = Cast<Float>(bigSize);
    let root = new inkCanvas();
    root.SetName(n"ctDetails");
    this.m_root = root;
    this.m_fill = CTStyle.Rect(root, n"fill", n"MainColors.FaintBlue", 1.0);
    this.m_top = CTStyle.Rect(root, n"edgeTop", n"MainColors.Blue", 1.0);
    this.m_bottom = CTStyle.Rect(root, n"edgeBottom", n"MainColors.Blue", 1.0);
    this.m_left = CTStyle.Rect(root, n"edgeLeft", n"MainColors.Blue", 1.0);
    this.m_right = CTStyle.Rect(root, n"edgeRight", n"MainColors.Blue", 1.0);
    this.m_title = CTStyle.Label(root, n"title", Cast<Int32>(this.m_row * 0.9), n"MainColors.Red", textHorizontalAlignment.Left);
    this.m_title.SetLetterCase(textLetterCase.UpperCase);
    this.m_pct = CTStyle.Label(root, n"pct", bigSize, n"MainColors.Blue", textHorizontalAlignment.Left);
    this.m_of = CTStyle.Label(root, n"of", Cast<Int32>(this.m_row * 0.65), n"MainColors.MildBlue", textHorizontalAlignment.Left);
    this.m_message = CTStyle.Label(root, n"message", rowSize, n"MainColors.Blue", textHorizontalAlignment.Left);
    this.BuildIcon(root);
    let names = CompletionFormat.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      ArrayPush(this.m_barBgs, CTStyle.Rect(root, n"barBg", n"MainColors.MildBlue", 0.35));
      ArrayPush(this.m_bars, CTStyle.Rect(root, n"bar", n"MainColors.Blue", 1.0));
      let label = CTStyle.Label(root, n"label", rowSize, n"MainColors.Blue", textHorizontalAlignment.Left);
      label.SetOverflowPolicy(textOverflowPolicy.AdjustToSize);  // a long name shrinks instead of running into the count
      ArrayPush(this.m_labels, label);
      ArrayPush(this.m_counts, CTStyle.Label(root, n"count", rowSize, n"MainColors.MildBlue", textHorizontalAlignment.Right));
      ArrayPush(this.m_pcts, CTStyle.Label(root, n"rowPct", rowSize, n"MainColors.Blue", textHorizontalAlignment.Right));
      ArrayPush(this.m_fails, CTStyle.Label(root, n"failed", Cast<Int32>(this.m_row * 0.55), n"MainColors.Red", textHorizontalAlignment.Left));
      i += 1;
    }
    this.ShowMessage("");
  }

  // ---- what it shows ----

  // Overall: title, the % large with "x of y (n failed)" beside it, then one row per category with quests.
  public func ShowFigures(f: ref<CTFigures>) {
    this.SetHeader("COMPLETION", f.overall);
    this.m_message.SetVisible(false);
    let top = this.RowsTop();
    let names = CompletionFormat.CategoryNames();
    let shown = 0;
    let i = 0;
    while i < ArraySize(names) {
      let b = f.cats[i];
      if b.total > 0 {
        let y = top + Cast<Float>(shown) * this.m_row * 2.2;
        this.SetRow(shown, y);
        this.m_labels[shown].SetText(CompletionFormat.CategoryLabel(names[i]));
        this.m_counts[shown].SetText(CompletionFormat.CountText(b));
        this.m_pcts[shown].SetText(CompletionFormat.PercentText(b.pct10));
        this.m_fails[shown].SetText(b.failed > 0 ? IntToString(b.failed) + " failed" : "");
        this.m_fails[shown].SetVisible(b.failed > 0);
        this.SetBar(shown, y + this.m_row * 1.25, b.pct10);
        shown += 1;
      }
      i += 1;
    }
    this.HideRowsFrom(shown);
    this.SetHeight(top + Cast<Float>(shown) * this.m_row * 2.2 + 16.0);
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
    this.SetBar(0, this.RowsTop(), b.pct10);
    this.SetHeight(this.RowsTop() + 40.0);
  }

  // While the selected save is read: the loading icon with one word beside it.
  public func ShowReading() {
    this.ShowMessage("Reading...");
    let pad = this.Pad();
    let side = this.IconSide();
    let top = 14.0 + this.m_row * 1.7;
    CTStyle.Place(this.m_icon, pad, top, side, side);
    CTStyle.Place(this.m_message, pad + side + this.m_row * 0.8, top + (side - this.m_row * 1.3) * 0.5, this.m_width - 2.0 * pad - side, this.m_row * 1.5);
    this.SetSpinning(true);
  }

  // What to do when no save is selected, and the reasons a save has no figures.
  public func ShowMessage(text: String) {
    this.SetSpinning(false);
    let pad = this.Pad();
    this.m_title.SetText("COMPLETION");
    this.m_title.SetVisible(true);
    this.m_pct.SetVisible(false);
    this.m_of.SetVisible(false);
    this.HideRowsFrom(0);
    CTStyle.Place(this.m_title, pad, 14.0, this.m_width - 2.0 * pad, this.m_row * 1.3);
    // wraps at the panel's inner width (load test 25: a one-line message ran past the right edge at 2560x1440)
    this.m_message.SetWrapping(true, this.m_width - 2.0 * pad);
    this.m_message.SetText(text);
    this.m_message.SetVisible(true);
    CTStyle.Place(this.m_message, pad, 14.0 + this.m_row * 1.9, this.m_width - 2.0 * pad, this.m_row * 3.2);
    this.SetHeight(14.0 + this.m_row * 1.9 + this.m_row * 3.2 + 16.0);
  }

  // ---- the loading icon ----

  // The game's own, as its Load Game screen shows it (load_game_menu.inkwidget, LoadingLogoSpinner): a turning ring over a faint
  // red circle, in a red frame. Built here from the same images, because that widget is part of the menu's own layout.
  private func BuildIcon(root: ref<inkCanvas>) {
    let side = this.IconSide();
    let loading = r"base\\gameplay\\gui\\fullscreen\\loading_screens\\default_loading\\default_loading.inkatlas";
    let icon = new inkCanvas();
    icon.SetName(n"loadingIcon");
    icon.SetAnchor(inkEAnchor.TopLeft);
    icon.SetInteractive(false);
    icon.SetVisible(false);
    icon.Reparent(root);
    this.m_icon = icon;
    CTStyle.Image(icon, loading, n"Frame", n"MainColors.Red", side, 1.0);
    CTStyle.Image(icon, loading, n"Circle", n"MainColors.Red", side * 0.8, 0.3);
    this.m_ring = CTStyle.Image(icon, r"base\\gameplay\\gui\\widgets\\notifications\\notification_game_saved.inkatlas", n"spinner", n"MainColors.Blue", side, 1.0);
  }

  private func IconSide() -> Float {
    return this.m_row * 3.0;
  }

  // One turn in two seconds, as the game's. Hover and button state both ask for one move: a turning icon is left alone.
  private func SetSpinning(on: Bool) {
    this.m_icon.SetVisible(on);
    if !on && IsDefined(this.m_spin) {
      this.m_spin.Stop();
      this.m_spin = null;
    }
    if on && !IsDefined(this.m_spin) {
      let turn = new inkAnimRotation();
      turn.SetStartRotation(0.0);
      turn.SetEndRotation(360.0);
      turn.SetDuration(2.0);
      let def = new inkAnimDef();
      def.AddInterpolator(turn);
      let options: inkAnimOptions;
      options.loopType = inkanimLoopType.Cycle;
      options.loopInfinite = true;
      this.m_spin = this.m_ring.PlayAnimationWithOptions(def, options);
    }
  }

  // ---- layout ----

  private func Pad() -> Float {
    return this.m_row * 0.5;
  }

  // where the rows (or the one bar of a category) start: below the title and the large %
  private func RowsTop() -> Float {
    return 14.0 + this.m_row * 0.9 * 1.5 + this.m_big * 1.35 + 14.0;
  }

  private func SetHeader(title: String, b: ref<CTBucket>) {
    this.SetSpinning(false);
    let pad = this.Pad();
    let inner = this.m_width - 2.0 * pad;
    let titleH = this.m_row * 0.9 * 1.5;
    this.m_title.SetText(title);
    this.m_title.SetVisible(true);
    CTStyle.Place(this.m_title, pad, 14.0, inner, titleH);
    // about 3.4 em for "100.0%"; "x of y" follows it, left aligned (as the 1.1.0 shots show it)
    let pctW = this.m_big * 3.4;
    this.m_pct.SetText(CompletionFormat.PercentText(b.pct10));
    this.m_pct.SetVisible(true);
    CTStyle.Place(this.m_pct, pad, 14.0 + titleH, pctW, this.m_big * 1.35);
    this.m_of.SetText(CompletionFormat.OfText(b));
    this.m_of.SetVisible(true);
    CTStyle.Place(this.m_of, pad + pctW, 14.0 + titleH + this.m_big * 0.5, inner - pctW, this.m_row * 1.0);
  }

  // label | done/total | % columns; the widths follow the row text size. Count and % sit by their right edges, so a long
  // name has the width up to the count text itself, not the count column
  private func SetRow(slot: Int32, y: Float) {
    let pad = this.Pad();
    let inner = this.m_width - 2.0 * pad;
    let pctW = this.m_row * 3.6;
    let countW = this.m_row * 3.0;
    let labelW = inner - pctW - countW;
    this.m_labels[slot].SetVisible(true);
    this.m_counts[slot].SetVisible(true);
    this.m_pcts[slot].SetVisible(true);
    CTStyle.Place(this.m_labels[slot], pad, y, labelW, this.m_row * 1.3);
    CTStyle.PlaceRight(this.m_counts[slot], pad + pctW, y, countW, this.m_row * 1.3);
    CTStyle.PlaceRight(this.m_pcts[slot], pad, y, pctW, this.m_row * 1.3);
    CTStyle.Place(this.m_fails[slot], pad, y + this.m_row * 1.4, inner, this.m_row * 0.7);
  }

  private func SetBar(slot: Int32, y: Float, pct10: Int32) {
    let pad = this.Pad();
    let track = this.m_width - 2.0 * pad;
    this.m_barBgs[slot].SetVisible(true);
    this.m_bars[slot].SetVisible(true);
    CTStyle.Place(this.m_barBgs[slot], pad, y, track, 4.0);
    CTStyle.Place(this.m_bars[slot], pad, y, track * CompletionFormat.BarFraction(pct10), 4.0);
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
