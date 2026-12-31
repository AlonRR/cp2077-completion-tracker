module CompletionTracker

// The missions of one category under the journal's completion tab (docs/mission-panels.md): a header with the category's figures,
// then "OPEN n" and its missions, "FINISHED n" and its missions, and how many are not found yet, never which.
// The list is a window of fixed rows over its lines: scrolling changes which line each row draws, so nothing needs clipping
// and only the rows on screen ask the journal for a name.

public class CTMissionList {
  private let m_root: ref<inkCanvas>;
  private let m_width: Float;
  private let m_title: wref<inkText>;
  private let m_pct: wref<inkText>;
  private let m_of: wref<inkText>;
  private let m_bar: wref<inkRectangle>;
  private let m_track: wref<inkRectangle>;
  private let m_thumb: wref<inkRectangle>;
  // one entry per row on screen
  private let m_hits: array<wref<inkWidget>>;
  private let m_marks: array<wref<inkRectangle>>;
  private let m_labels: array<wref<inkText>>;
  private let m_tags: array<wref<inkText>>;
  // one entry per line of the list
  private let m_kinds: array<Int32>;   // 0 a header, 1 open, 2 finished, 3 failed, 4 the last line
  private let m_hashes: array<Int32>;  // a mission's journal hash, 0 on the other lines
  private let m_texts: array<String>;  // the other lines' text
  private let m_journal: wref<JournalManager>;
  private let m_cat: Int32;
  private let m_offset: Int32;         // the line the first row draws
  private let m_current: Int32;        // the current mission's line, -1 for none
  private let m_hovered: Int32;        // the row under the mouse, -1 for none

  public static func Create(width: Float) -> ref<CTMissionList> {
    let list = new CTMissionList();
    list.Init(width);
    return list;
  }

  public func Root() -> ref<inkCanvas> {
    return this.m_root;
  }

  public func Hits() -> array<wref<inkWidget>> {
    return this.m_hits;
  }

  public static func Rows() -> Int32 {
    return 12;
  }

  private func Init(width: Float) {
    this.m_width = width;
    this.m_cat = -1;
    this.m_current = -1;
    this.m_hovered = -1;
    let root = new inkCanvas();
    root.SetName(n"ctMissionList");
    this.m_root = root;
    // takes the mouse for the whole column, so nothing of the game's own list under it answers
    let back = CTStyle.Rect(root, n"ctMissionBg", n"MainColors.Fullscreen_PrimaryBackgroundDarkest", 0.6);
    CTStyle.Place(back, 0.0, 0.0, width, 1500.0);
    back.SetInteractive(true);
    let head = CTStyle.Rect(root, n"ctMissionHead", n"MainColors.FaintBlue", 1.0);
    CTStyle.Place(head, 0.0, 0.0, width, 240.0);
    let top = CTStyle.Rect(root, n"ctMissionTop", n"MainColors.Blue", 1.0);
    CTStyle.Place(top, 0.0, 0.0, width, 2.0);
    let bottom = CTStyle.Rect(root, n"ctMissionBottom", n"MainColors.Blue", 1.0);
    CTStyle.Place(bottom, 0.0, 238.0, width, 2.0);
    this.m_title = CTStyle.Label(root, n"ctMissionTitle", 38, n"MainColors.Red", textHorizontalAlignment.Left);
    this.m_title.SetLetterCase(textLetterCase.UpperCase);
    CTStyle.Place(this.m_title, 30.0, 14.0, width - 60.0, 54.0);
    this.m_pct = CTStyle.Label(root, n"ctMissionPct", 84, n"MainColors.Blue", textHorizontalAlignment.Left);
    CTStyle.Place(this.m_pct, 30.0, 72.0, 330.0, 110.0);
    this.m_of = CTStyle.Label(root, n"ctMissionOf", 44, n"MainColors.MildBlue", textHorizontalAlignment.Left);
    CTStyle.Place(this.m_of, 370.0, 104.0, width - 400.0, 60.0);
    let barBg = CTStyle.Rect(root, n"ctMissionBarBg", n"MainColors.MildBlue", 0.35);
    CTStyle.Place(barBg, 30.0, 210.0, width - 60.0, 6.0);
    this.m_bar = CTStyle.Rect(root, n"ctMissionBar", n"MainColors.Blue", 1.0);
    let i = 0;
    while i < CTMissionList.Rows() {
      let y = 276.0 + Cast<Float>(i) * 102.0;
      let hit = CTStyle.Rect(root, n"ctMissionRow", n"MainColors.FaintBlue", 0.01);
      CTStyle.Place(hit, 0.0, y, width - 24.0, 102.0);
      hit.SetInteractive(true);  // no gap to the next row: there the last one would stay marked and not answer
      let mark = CTStyle.Rect(root, n"ctMissionMark", n"MainColors.Red", 1.0);
      CTStyle.Place(mark, 0.0, y, 6.0, 102.0);
      let label = CTStyle.Label(root, n"ctMissionName", 44, n"MainColors.Blue", textHorizontalAlignment.Left);
      label.SetOverflowPolicy(textOverflowPolicy.AdjustToSize);  // a long name shrinks instead of running into "Failed"
      CTStyle.Place(label, 30.0, y + 18.0, width - 260.0, 64.0);
      let tag = CTStyle.Label(root, n"ctMissionTag", 44, n"MainColors.Red", textHorizontalAlignment.Right);
      CTStyle.PlaceRight(tag, 48.0, y + 18.0, 170.0, 64.0);
      ArrayPush(this.m_hits, hit);
      ArrayPush(this.m_marks, mark);
      ArrayPush(this.m_labels, label);
      ArrayPush(this.m_tags, tag);
      i += 1;
    }
    this.m_track = CTStyle.Rect(root, n"ctMissionScroll", n"MainColors.Red", 0.25);
    CTStyle.Place(this.m_track, width - 8.0, 276.0, 6.0, this.RowsHeight());
    this.m_thumb = CTStyle.Rect(root, n"ctMissionThumb", n"MainColors.Red", 1.0);
    root.SetSize(new Vector2(width, 1500.0));
    this.Paint();
  }

  private func RowsHeight() -> Float {
    return 102.0 * Cast<Float>(CTMissionList.Rows());
  }

  // ---- what it shows ----

  // Category cat of these figures. The same category again (a fresh count) keeps the place and the current mission.
  public func Show(f: ref<CTFigures>, cat: Int32, journal: wref<JournalManager>) {
    let b = f.cats[cat];
    let m = f.missions[cat];
    let names = CompletionFormat.CategoryNames();
    let was = this.CurrentHash();
    if cat != this.m_cat {
      this.m_offset = 0;
      was = 0;
    }
    this.m_cat = cat;
    this.m_journal = journal;
    this.m_title.SetText(CompletionFormat.CategoryLabel(names[cat]));
    this.m_pct.SetText(CompletionFormat.PercentText(b.pct10));
    this.m_of.SetText(CompletionFormat.OfText(b));
    CTStyle.Place(this.m_bar, 30.0, 210.0, (this.m_width - 60.0) * CompletionFormat.BarFraction(b.pct10), 6.0);
    ArrayClear(this.m_kinds);
    ArrayClear(this.m_hashes);
    ArrayClear(this.m_texts);
    this.AddHeader("OPEN  ", ArraySize(m.open));
    this.AddMissions(m.open, 1);
    this.AddHeader("FINISHED  ", ArraySize(m.finished) + ArraySize(m.failed));
    this.AddMissions(m.finished, 2);
    this.AddMissions(m.failed, 3);
    let rest = b.total - m.Count();
    // the lists come apart from the figures: when they don't match, some never arrived and the rest is not known
    if rest > 0 && ArraySize(m.finished) + ArraySize(m.failed) == b.done {
      this.AddLine(4, 0, IntToString(rest) + " not found yet");
    }
    this.m_current = was == 0 ? -1 : ArrayFindFirst(this.m_hashes, was);
    if this.m_offset > this.MaxOffset() {
      this.m_offset = this.MaxOffset();
    }
    this.Paint();
  }

  private func AddLine(kind: Int32, hash: Int32, text: String) {
    ArrayPush(this.m_kinds, kind);
    ArrayPush(this.m_hashes, hash);
    ArrayPush(this.m_texts, text);
  }

  private func AddHeader(text: String, count: Int32) {
    if count > 0 {
      this.AddLine(0, 0, text + IntToString(count));
    }
  }

  private func AddMissions(hashes: array<Int32>, kind: Int32) {
    let i = 0;
    while i < ArraySize(hashes) {
      this.AddLine(kind, hashes[i], "");
      i += 1;
    }
  }

  // ---- the current mission ----

  private func IsMission(line: Int32) -> Bool {
    return line >= 0 && line < ArraySize(this.m_kinds) && this.m_kinds[line] >= 1 && this.m_kinds[line] <= 3;
  }

  // The row an event's target is, or -1.
  public func RowOf(target: wref<inkWidget>) -> Int32 {
    return ArrayFindFirst(this.m_hits, target);
  }

  // The mission's line in this row, or -1.
  public func LineOf(row: Int32) -> Int32 {
    return row >= 0 && this.IsMission(row + this.m_offset) ? row + this.m_offset : -1;
  }

  // What the pad's frame goes round for the current mission; null when it is not on screen.
  public func MarkedHit() -> wref<inkWidget> {
    let row = this.m_current - this.m_offset;
    if this.m_current < 0 || row < 0 || row >= ArraySize(this.m_hits) {
      return null;
    }
    return this.m_hits[row];
  }

  public func SetHovered(row: Int32) {
    this.m_hovered = row;
  }

  public func Hovered() -> Int32 {
    return this.m_hovered;
  }

  public func SetCurrentLine(line: Int32) {
    this.m_current = this.IsMission(line) ? line : -1;
    this.Paint();
  }

  public func HasCurrent() -> Bool {
    return this.IsMission(this.m_current);
  }

  public func CurrentIsOpen() -> Bool {
    return this.HasCurrent() && this.m_kinds[this.m_current] == 1;
  }

  public func CurrentQuest() -> wref<JournalQuest> {
    return this.HasCurrent() ? this.QuestOf(this.m_current) : null;
  }

  private func CurrentHash() -> Int32 {
    return this.HasCurrent() ? this.m_hashes[this.m_current] : 0;
  }

  // One mission up or down, over the header lines, stopping at the ends; with none current, the first one.
  public func Move(delta: Int32) {
    let line = this.HasCurrent() ? this.m_current + delta : 0;
    let step = this.HasCurrent() ? delta : 1;
    while line >= 0 && line < ArraySize(this.m_kinds) && !this.IsMission(line) {
      line += step;
    }
    if this.IsMission(line) {
      this.m_current = line;
    }
    this.Reveal(this.m_current);
    this.Paint();
  }

  // ---- scrolling ----

  private func MaxOffset() -> Int32 {
    let over = ArraySize(this.m_kinds) - CTMissionList.Rows();
    return over > 0 ? over : 0;
  }

  // Scrolls just far enough to have this line on screen; the first mission brings the header above it along, the last one the
  // last line below it.
  private func Reveal(line: Int32) {
    if line < 0 {
      return;
    }
    let first = line > 0 && this.m_kinds[line - 1] == 0 ? line - 1 : line;
    let last = line + 2 == ArraySize(this.m_kinds) && this.m_kinds[line + 1] == 4 ? line + 1 : line;
    if first < this.m_offset {
      this.m_offset = first;
    } else if last >= this.m_offset + CTMissionList.Rows() {
      this.m_offset = last - CTMissionList.Rows() + 1;
    }
  }

  public func Scroll(lines: Int32) {
    let to = this.m_offset + lines;
    if to > this.MaxOffset() { to = this.MaxOffset(); }
    if to < 0 { to = 0; }
    this.m_offset = to;
    this.Paint();
  }

  // ---- drawing ----

  private func QuestOf(line: Int32) -> wref<JournalQuest> {
    if !IsDefined(this.m_journal) {
      return null;
    }
    return this.m_journal.GetEntry(Cast<Uint32>(this.m_hashes[line])) as JournalQuest;
  }

  private func TitleOf(line: Int32) -> String {
    let quest = this.QuestOf(line);
    return IsDefined(quest) ? quest.GetTitle(this.m_journal) : "Unnamed mission";
  }

  private func Paint() {
    let i = 0;
    while i < ArraySize(this.m_hits) {
      let line = i + this.m_offset;
      let used = line < ArraySize(this.m_kinds);
      let kind = used ? this.m_kinds[line] : 0;
      let mission = this.IsMission(line);
      let current = mission && line == this.m_current;
      this.m_hits[i].SetVisible(mission);
      this.m_hits[i].SetOpacity(current ? 1.0 : 0.01);
      this.m_marks[i].SetVisible(current);
      this.m_labels[i].SetVisible(used);
      this.m_tags[i].SetVisible(kind == 3);
      if used {
        this.m_labels[i].SetText(mission ? this.TitleOf(line) : this.m_texts[line]);
        CTStyle.Theme(this.m_labels[i], kind == 0 ? n"MainColors.Red" : (kind == 1 ? n"MainColors.Blue" : n"MainColors.MildBlue"));
        this.m_tags[i].SetText(kind == 3 ? "Failed" : "");
      }
      i += 1;
    }
    let over = this.MaxOffset();
    this.m_track.SetVisible(over > 0);
    this.m_thumb.SetVisible(over > 0);
    if over > 0 {
      let h = this.RowsHeight() * Cast<Float>(CTMissionList.Rows()) / Cast<Float>(ArraySize(this.m_kinds));
      let y = (this.RowsHeight() - h) * Cast<Float>(this.m_offset) / Cast<Float>(over);
      CTStyle.Place(this.m_thumb, this.m_width - 8.0, 276.0 + y, 6.0, h);
    }
  }
}
