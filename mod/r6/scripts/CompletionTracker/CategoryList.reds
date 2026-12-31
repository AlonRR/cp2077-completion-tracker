module CompletionTracker

// D37 (12 Dec 2026): the rows the journal's completion tab shows in place of the quest list, one per category with quests,
// in the load-screen panel's order ("Main 27/41"). The game's virtual list cannot be fed anything but its own quest data (its
// item controller reads QuestListItemData), so these are our own rows in the list's place, drawn with the theme colours.
// A row is one invisible-until-hovered hit rectangle with two texts over it; the controller (JournalTab.reds) registers its
// mouse callbacks and asks RowOf which row an event hit.

public class CTCategoryList {
  private let m_root: ref<inkCanvas>;
  private let m_width: Float;
  private let m_hits: array<wref<inkWidget>>;
  private let m_marks: array<wref<inkRectangle>>;
  private let m_labels: array<wref<inkText>>;
  private let m_counts: array<wref<inkText>>;
  private let m_cats: array<Int32>;  // the category index each row shows, -1 for an unused row
  private let m_selected: Int32;
  private let m_hovered: Int32;

  public static func Create(width: Float) -> ref<CTCategoryList> {
    let list = new CTCategoryList();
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
    root.SetName(n"ctCategoryList");
    this.m_root = root;
    let names = CompletionFormat.CategoryNames();
    let i = 0;
    while i < ArraySize(names) {
      // 160 high every 171 units, like the quest rows beside it (about 57 px apart on a 1280x720 screen)
      let y = Cast<Float>(i) * 171.0;
      let back = CTStyle.Rect(root, n"ctRowBg", n"MainColors.Fullscreen_PrimaryBackgroundDarkest", 0.6);
      CTStyle.Place(back, 0.0, y, width, 160.0);
      let hit = CTStyle.Rect(root, n"ctRow", n"MainColors.FaintBlue", 0.01);
      CTStyle.Place(hit, 0.0, y, width, 160.0);
      hit.SetInteractive(true);
      let mark = CTStyle.Rect(root, n"ctMark", n"MainColors.Red", 1.0);
      CTStyle.Place(mark, 0.0, y, 6.0, 160.0);
      let label = CTStyle.Label(root, n"ctLabel", 44, n"MainColors.Blue", textHorizontalAlignment.Left);
      CTStyle.Place(label, 48.0, y + 48.0, width * 0.55, 64.0);
      let count = CTStyle.Label(root, n"ctCount", 44, n"MainColors.MildBlue", textHorizontalAlignment.Right);
      CTStyle.Place(count, width - 48.0 - 300.0, y + 48.0, 300.0, 64.0);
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

  // Keyboard and pad (D39): up or down moves the selection one used row, stopping at the ends; nothing selected yet
  // starts at the first row going down, the last going up.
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

  // What the pad's frame goes round for the marked row; null when none is marked.
  public func MarkedHit() -> wref<inkWidget> {
    if this.m_selected < 0 || this.m_selected >= ArraySize(this.m_hits) {
      return null;
    }
    return this.m_hits[this.m_selected];
  }

  public func Hovered() -> Int32 {
    return this.m_hovered;
  }

  // One row per category with quests (Mods included when present), in the fixed category order.
  public func Show(f: ref<CTFigures>) {
    let names = CompletionFormat.CategoryNames();
    let shown = 0;
    let i = 0;
    while i < ArraySize(names) {
      let b = f.cats[i];
      if b.total > 0 {
        this.m_labels[shown].SetText(CompletionFormat.CategoryLabel(names[i]));
        this.m_counts[shown].SetText(CompletionFormat.CountText(b));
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
