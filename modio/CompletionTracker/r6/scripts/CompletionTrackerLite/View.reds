// The widgets of the completion tab: the category rows that take the quest list's place, and a pane that takes the details
// pane's place. Both are the Nexus edition's (CategoryList.reds, DetailsPanel.reds), cut down; every colour is bound to the game's
// own theme, and everything is plain vanilla ink widgets (no Codeware).

public abstract class CTLStyle {
  // Bind the widget's tint to a theme colour (the syntax loadGameMenu.script uses).
  public static func Theme(w: ref<inkWidget>, colour: CName) {
    w.SetStyle(r"base\\gameplay\\gui\\common\\main_colors.inkstyle");
    w.BindProperty(n"tintColor", colour);
  }

  public static func Place(w: ref<inkWidget>, x: Float, y: Float, width: Float, height: Float) {
    w.SetMargin(new inkMargin(x, y, 0.0, 0.0));
    w.SetSize(new Vector2(width, height));
  }

  public static func Rect(parent: ref<inkCompoundWidget>, name: CName, colour: CName, opacity: Float) -> ref<inkRectangle> {
    let r = new inkRectangle();
    r.SetName(name);
    r.SetAnchor(inkEAnchor.TopLeft);
    r.SetOpacity(opacity);
    CTLStyle.Theme(r, colour);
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
    CTLStyle.Theme(t, colour);
    t.Reparent(parent);
    return t;
  }
}

// One row per category with quests, in the fixed category order ("Main 27/41"). A row is one hit rectangle with two texts over it.
public class CTLCategoryList {
  private let m_root: ref<inkCanvas>;
  private let m_width: Float;
  private let m_hits: array<wref<inkWidget>>;
  private let m_marks: array<wref<inkRectangle>>;
  private let m_labels: array<wref<inkText>>;
  private let m_counts: array<wref<inkText>>;
  private let m_cats: array<Int32>;  // the category index each row shows, -1 for an unused row
  private let m_selected: Int32;
  private let m_hovered: Int32;

  public static func Create(width: Float) -> ref<CTLCategoryList> {
    let list = new CTLCategoryList();
    list.Init(width);
    return list;
  }

  public func Root() -> ref<inkCanvas> {
    return this.m_root;
  }

  public func Hits() -> array<wref<inkWidget>> {
    return this.m_hits;
  }

  private func Init(width: Float) {
    this.m_width = width;
    this.m_selected = -1;
    this.m_hovered = -1;
    let root = new inkCanvas();
    root.SetName(n"ctlCategoryList");
    this.m_root = root;
    let names = CTLCount.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      let y = Cast<Float>(i) * 171.0;
      let back = CTLStyle.Rect(root, n"ctlRowBg", n"MainColors.Fullscreen_PrimaryBackgroundDarkest", 0.6);
      CTLStyle.Place(back, 0.0, y, width, 160.0);
      let hit = CTLStyle.Rect(root, n"ctlRow", n"MainColors.FaintBlue", 0.01);
      CTLStyle.Place(hit, 0.0, y, width, 160.0);
      hit.SetInteractive(true);
      let mark = CTLStyle.Rect(root, n"ctlMark", n"MainColors.Red", 1.0);
      CTLStyle.Place(mark, 0.0, y, 6.0, 160.0);
      let label = CTLStyle.Label(root, n"ctlLabel", 44, n"MainColors.Blue", textHorizontalAlignment.Left);
      CTLStyle.Place(label, 48.0, y + 48.0, width * 0.55, 64.0);
      let count = CTLStyle.Label(root, n"ctlCount", 44, n"MainColors.MildBlue", textHorizontalAlignment.Right);
      CTLStyle.Place(count, width - 48.0 - 300.0, y + 48.0, 300.0, 64.0);
      ArrayPush(this.m_hits, hit);
      ArrayPush(this.m_marks, mark);
      ArrayPush(this.m_labels, label);
      ArrayPush(this.m_counts, count);
      ArrayPush(this.m_cats, -1);
      i += 1;
    }
    this.Paint();
  }

  // The row an event's target is, or -1.
  public func RowOf(target: wref<inkWidget>) -> Int32 {
    return ArrayFindFirst(this.m_hits, target);
  }

  public func CategoryOf(row: Int32) -> Int32 {
    if row < 0 || row >= ArraySize(this.m_cats) {
      return -1;
    }
    return this.m_cats[row];
  }

  public func SetHovered(row: Int32) {
    this.m_hovered = row;
    this.Paint();
  }

  public func SetSelected(row: Int32) {
    this.m_selected = row;
    this.Paint();
  }

  // Keyboard and pad: up or down moves the selection one used row, stopping at the ends.
  public func Move(delta: Int32) {
    let used = this.UsedRows();
    if used <= 0 {
      return;
    }
    let row = this.m_selected;
    if row < 0 {
      row = delta > 0 ? 0 : used - 1;
    } else {
      row += delta;
    }
    if row < 0 { row = 0; }
    if row > used - 1 { row = used - 1; }
    this.SetSelected(row);
  }

  public func UsedRows() -> Int32 {
    let used = 0;
    while used < ArraySize(this.m_cats) && this.m_cats[used] >= 0 {
      used += 1;
    }
    return used;
  }

  public func Selected() -> Int32 {
    return this.m_selected;
  }

  public func Hovered() -> Int32 {
    return this.m_hovered;
  }

  public func Show(f: ref<CTLFigures>) {
    let names = CTLCount.CategoryNames();
    let shown = 0;
    let i = 0;
    while i < ArraySize(names) {
      let b = f.cats[i];
      if b.total > 0 {
        this.m_labels[shown].SetText(CTLFormat.CategoryLabel(names[i]));
        this.m_counts[shown].SetText(CTLFormat.CountText(b));
        this.m_cats[shown] = i;
        shown += 1;
      }
      i += 1;
    }
    while shown < ArraySize(this.m_cats) {
      this.m_cats[shown] = -1;
      shown += 1;
    }
    this.m_root.SetSize(new Vector2(this.m_width, 171.0 * Cast<Float>(ArraySize(this.m_cats))));
    this.Paint();
  }

  private func Paint() {
    let i = 0;
    while i < ArraySize(this.m_cats) {
      let used = this.m_cats[i] >= 0;
      let lit = used && (i == this.m_hovered || i == this.m_selected);
      this.m_hits[i].SetVisible(used);
      this.m_hits[i].SetOpacity(lit ? 1.0 : 0.01);
      this.m_marks[i].SetVisible(used && i == this.m_selected);
      this.m_labels[i].SetVisible(used);
      this.m_counts[i].SetVisible(used);
      i += 1;
    }
  }
}

// The pane: a title, the % large with "x of y (n failed)" beside it, and one bar. Shows the overall figures, or one category's.
public class CTLDetailsView {
  private let m_root: ref<inkCanvas>;
  private let m_title: wref<inkText>;
  private let m_pct: wref<inkText>;
  private let m_of: wref<inkText>;
  private let m_message: wref<inkText>;
  private let m_barBg: wref<inkRectangle>;
  private let m_bar: wref<inkRectangle>;
  private let m_width: Float;

  public static func Create(width: Float) -> ref<CTLDetailsView> {
    let view = new CTLDetailsView();
    view.Init(width);
    return view;
  }

  public func Root() -> ref<inkCanvas> {
    return this.m_root;
  }

  private func Init(width: Float) {
    this.m_width = width;
    let root = new inkCanvas();
    root.SetName(n"ctlDetails");
    this.m_root = root;
    let h = 520.0;
    root.SetSize(new Vector2(width, h));
    let fill = CTLStyle.Rect(root, n"fill", n"MainColors.FaintBlue", 1.0);
    CTLStyle.Place(fill, 0.0, 0.0, width, h);
    let top = CTLStyle.Rect(root, n"edgeTop", n"MainColors.Blue", 1.0);
    CTLStyle.Place(top, 0.0, 0.0, width, 2.0);
    let bottom = CTLStyle.Rect(root, n"edgeBottom", n"MainColors.Blue", 1.0);
    CTLStyle.Place(bottom, 0.0, h - 2.0, width, 2.0);
    this.m_title = CTLStyle.Label(root, n"title", 38, n"MainColors.Red", textHorizontalAlignment.Left);
    this.m_title.SetLetterCase(textLetterCase.UpperCase);
    CTLStyle.Place(this.m_title, 21.0, 14.0, width - 42.0, 60.0);
    this.m_pct = CTLStyle.Label(root, n"pct", 96, n"MainColors.Blue", textHorizontalAlignment.Left);
    CTLStyle.Place(this.m_pct, 21.0, 90.0, 96.0 * 3.4, 130.0);
    this.m_of = CTLStyle.Label(root, n"of", 27, n"MainColors.MildBlue", textHorizontalAlignment.Left);
    CTLStyle.Place(this.m_of, 21.0 + 96.0 * 3.4, 140.0, width - 42.0 - 96.0 * 3.4, 50.0);
    this.m_message = CTLStyle.Label(root, n"message", 42, n"MainColors.Blue", textHorizontalAlignment.Left);
    CTLStyle.Place(this.m_message, 21.0, 100.0, width - 42.0, 130.0);
    this.m_barBg = CTLStyle.Rect(root, n"barBg", n"MainColors.MildBlue", 0.35);
    CTLStyle.Place(this.m_barBg, 21.0, 240.0, width - 42.0, 4.0);
    this.m_bar = CTLStyle.Rect(root, n"bar", n"MainColors.Blue", 1.0);
    CTLStyle.Place(this.m_bar, 21.0, 240.0, 0.0, 4.0);
    this.ShowMessage("");
  }

  public func ShowMessage(text: String) {
    this.m_title.SetText("COMPLETION");
    this.m_pct.SetVisible(false);
    this.m_of.SetVisible(false);
    this.m_barBg.SetVisible(false);
    this.m_bar.SetVisible(false);
    this.m_message.SetText(text);
    this.m_message.SetVisible(true);
  }

  // index -1: the overall figures; otherwise that category's.
  public func Show(f: ref<CTLFigures>, index: Int32) {
    let b = f.overall;
    let title = "Completion";
    let names = CTLCount.CategoryNames();
    if index >= 0 && index < ArraySize(names) {
      b = f.cats[index];
      title = CTLFormat.CategoryLabel(names[index]);
    }
    let pct10 = CTLFormat.Pct10(b);
    this.m_title.SetText(title);
    this.m_message.SetVisible(false);
    this.m_pct.SetText(CTLFormat.PercentText(pct10));
    this.m_of.SetText(CTLFormat.OfText(b));
    this.m_pct.SetVisible(true);
    this.m_of.SetVisible(true);
    this.m_barBg.SetVisible(true);
    this.m_bar.SetVisible(true);
    CTLStyle.Place(this.m_bar, 21.0, 240.0, (this.m_width - 42.0) * CTLFormat.BarFraction(pct10), 4.0);
  }
}
