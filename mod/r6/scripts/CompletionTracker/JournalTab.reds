module CompletionTracker

// D34 (amended 12 Dec 2026) and D37: a completion tab in the journal's quest filter row. It is the game's own 'filterButton'
// item, spawned into m_filtersList after the four filters and entered in m_filters, so the A/D cycle reaches it and a click
// selects it like the others. While it is the active filter the quest list and the right-hand pane are replaced by our
// category rows (CategoryList.reds) and details (DetailsPanel.reds); any other filter restores the game's own.
// The text comes from CompletionSystem; this file only hosts the widgets.

@addField(questLogGameController)
private let m_ctTabCtrl: wref<QuestListFilterButtonController>;

@addField(questLogGameController)
private let m_ctTabWidget: wref<inkWidget>;

@addField(questLogGameController)
private let m_ctList: ref<CTCategoryList>;

@addField(questLogGameController)
private let m_ctView: ref<CTDetailsView>;

@addField(questLogGameController)
private let m_ctOn: Bool;

@addField(questLogGameController)
private let m_ctShown: Bool;

@addField(questLogGameController)
private let m_ctPaneWas: Bool;

@addField(questLogGameController)
private let m_ctTabDumped: Bool;

// The button's counter is a text widget of its own; SetCounter(Int32) can only print a number, so the % goes in directly.
@addMethod(QuestListFilterButtonController)
public func CTSetText(text: String) {
  inkTextRef.SetText(this.m_counter, text);
}

// D62 (a): the counter's text starts at 84, clear of the icon, and grows to the right (anchored by its left edge).
@addMethod(QuestListFilterButtonController)
public func CTPlaceCounter() {
  let counter = inkWidgetRef.Get(this.m_counter);
  counter.SetAnchor(inkEAnchor.CenterLeft);
  counter.SetAnchorPoint(new Vector2(0.0, 0.5));
  counter.SetMargin(new inkMargin(84.0, 0.0, 0.0, 0.0));
}

// D62 (a): the tick icon covered the start of the percentage; SidecarStore.DumpTree logs the layout around this widget.
@addMethod(QuestListFilterButtonController)
public func CTCounterWidget() -> ref<inkWidget> {
  return inkWidgetRef.Get(this.m_counter);
}

// What the game's quest list does while our tab is the active filter: the one place to change it (D37). Our tab reports this
// type, so the game's own filter code (SetFilter(GetType())) leaves the quest list as the All filter shows it, and CTShow
// then hides that list behind our rows.
@addMethod(questLogGameController)
public func CTTabListFilter() -> QuestListItemType {
  return QuestListItemType.All;
}

// D43: a line for the diagnostic ring, through the system (which hands it to SidecarStore).
@addMethod(questLogGameController)
private func CTSay(text: String) {
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if IsDefined(system) {
    system.Say(text);
  }
}

@wrapMethod(questLogGameController)
protected cb func OnInitialize() -> Bool {
  let result = wrappedMethod();
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if IsDefined(system) {
    this.CTSay("journal OnInitialize: system found, spawning the tab");
    system.AttachJournal(this);
    // queued after the game's four filter buttons, so it is laid out and cycled after them
    this.AsyncSpawnFromLocal(inkWidgetRef.Get(this.m_filtersList), n"filterButton", this, n"OnCTTabSpawned");
    // the screen was opened: ask Lua for a fresh count (it polls TakeRefreshRequest)
    system.RequestRefresh();
  } else {
    let store = SidecarStore.Get();
    if IsDefined(store) {
      store.Diag("journal OnInitialize: CompletionSystem not found");
    }
  }
  return result;
}

// As OnFilterButtonSpawned (questLog.script line 186) does for the game's filters, minus the counting.
@addMethod(questLogGameController)
protected cb func OnCTTabSpawned(widget: ref<inkWidget>, userData: ref<IScriptable>) -> Bool {
  let ctrl = widget.GetController() as QuestListFilterButtonController;
  this.CTSay("tab spawned, controller " + ToString(IsDefined(ctrl)));
  if !IsDefined(ctrl) {
    return true;
  }
  ArrayPush(this.m_filters, ctrl);
  widget.SetHAlign(inkEHorizontalAlign.Left);
  widget.SetVAlign(inkEVerticalAlign.Top);
  widget.RegisterToCallback(n"OnRelease", this, n"OnFilterReleased");
  ctrl.SetData(QuestListItemType.Finished);  // the icon of the completed-quests filter
  ctrl.SetCounter(1);
  // D62 (a): room for "100.0%" right of the tick icon. The game's button is 177 wide with its counter centred at 112, so a
  // percentage ran over the icon (which ends at 72); ours is 50 wider and starts the text at 84 (load test 22a layout).
  widget.SetWidth(227.0);
  ctrl.CTPlaceCounter();
  ctrl.m_filterType = this.CTTabListFilter();
  this.m_ctTabCtrl = ctrl;
  this.m_ctTabWidget = widget;
  this.CTRefresh();
  return true;
}

@wrapMethod(questLogGameController)
protected cb func OnJournalReady(entryHash: Uint32, className: CName, notifyOption: JournalNotifyOption, changeType: JournalChangeType) -> Bool {
  let result = wrappedMethod(entryHash, className, notifyOption, changeType);
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if IsDefined(system) {
    system.UpdateJournal();
  }
  return result;
}

// ---- noticing which filter is active: after the game's own code has chosen ----

@wrapMethod(questLogGameController)
protected cb func OnFilterReleased(evt: ref<inkPointerEvent>) -> Bool {
  let result = wrappedMethod(evt);
  this.CTSync();
  return result;
}

@wrapMethod(questLogGameController)
private func NavigateCustomFilters(option: ECustomFilterDPadNavigationOption) {
  wrappedMethod(option);
  this.CTSync();
}

// The game shows the selected quest in its pane whenever a quest is selected or hovered; keep our pane over it.
@wrapMethod(questLogGameController)
protected cb func OnQuestListItemSelected(e: ref<QuestlListItemSelected>) -> Bool {
  let result = wrappedMethod(e);
  this.CTKeepPane();
  return result;
}

@wrapMethod(questLogGameController)
protected cb func OnQuestlListItemDelayedHover(evt: ref<QuestlListItemDelayedHover>) -> Bool {
  let result = wrappedMethod(evt);
  this.CTKeepPane();
  return result;
}

// 'track' toggles the tracking of the selected quest (questLog.script 358-366) unless the event is already handled; under our
// tab that quest is not on screen, so the key is taken first.
// D39: up and down move the highlight over our rows. The game's own lists take 'navigate_up' and 'navigate_down' (names in its
// script bundle; 'up_button' and 'down_button' are the other pair it has); the event is consumed so it does not also move
// the focus frame onto the filter button.
@wrapMethod(questLogGameController)
protected cb func OnReleaseInput(e: ref<inkPointerEvent>) -> Bool {
  if this.m_ctOn {
    if e.IsAction(n"track") {
      e.Handle();
    } else if e.IsAction(n"navigate_down") || e.IsAction(n"down_button") {
      e.Handle();
      e.Consume();
      this.m_ctList.Move(1);
      this.CTShowPane();
    } else if e.IsAction(n"navigate_up") || e.IsAction(n"up_button") {
      e.Handle();
      e.Consume();
      this.m_ctList.Move(-1);
      this.CTShowPane();
    } else if e.IsAction(n"click") || e.IsAction(n"tap") {
      this.CTClickRow(this.m_ctList.RowOf(e.GetTarget()));
    }
  }
  return wrappedMethod(e);
}

@addMethod(questLogGameController)
private func CTSync() {
  let on = IsDefined(this.m_ctTabCtrl) && this.m_activeFilter == this.m_ctTabCtrl;
  this.m_ctOn = on;
  this.CTShow(on);
}

@addMethod(questLogGameController)
private func CTKeepPane() {
  if this.m_ctOn {
    this.CTShow(true);
  }
}

// ---- our rows and pane, in the places of the game's list and pane ----

// Our rows and pane hang on the screen's root, at the places the game's own list and pane occupy on the 3840 x 2160 canvas
// (measured on a 1280 x 720 screenshot of the journal, times three): rows 351 from the left, 420 down, 1420 wide; pane 1965 from the
// left, 300 down, 1605 wide. Load test 1: rows parented beside the game's list never showed, and a pane that copied the game
// widget's anchor sat small at the top right.
@addMethod(questLogGameController)
private func CTBuild() {
  if IsDefined(this.m_ctList) && IsDefined(this.m_ctView) {
    return;
  }
  let root = this.GetRootCompoundWidget();
  if !IsDefined(root) {
    return;
  }
  let list = CTCategoryList.Create(1420.0);
  let listRoot = list.Root();
  listRoot.SetAnchor(inkEAnchor.TopLeft);
  listRoot.SetMargin(new inkMargin(351.0, 420.0, 0.0, 0.0));
  listRoot.Reparent(root);
  let hits = list.Hits();
  let i = 0;
  while i < ArraySize(hits) {
    hits[i].RegisterToCallback(n"OnHoverOver", this, n"OnCTRowOver");
    hits[i].RegisterToCallback(n"OnHoverOut", this, n"OnCTRowOut");
    i += 1;
  }
  let view = CTDetailsView.Create(1605.0, 42, 96);
  let viewRoot = view.Root();
  viewRoot.SetAnchor(inkEAnchor.TopLeft);
  viewRoot.SetMargin(new inkMargin(1965.0, 300.0, 0.0, 0.0));
  viewRoot.Reparent(root);
  this.m_ctList = list;
  this.m_ctView = view;
}

@addMethod(questLogGameController)
private func CTShow(on: Bool) {
  let game = inkWidgetRef.Get(this.m_virtualList);
  if on {
    this.CTBuild();
    if !IsDefined(this.m_ctList) || !IsDefined(this.m_ctView) {
      return;  // the layout was not as expected: leave the game's own list showing
    }
    if !this.m_ctShown {
      this.m_ctPaneWas = inkWidgetRef.IsVisible(this.m_detailsPanel);
      this.m_ctShown = true;
    }
    if !this.m_ctTabDumped && IsDefined(this.m_ctTabCtrl) {
      this.m_ctTabDumped = true;
      let store = SidecarStore.Get();
      if IsDefined(store) {
        store.DumpTree("tabdump", this.m_ctTabCtrl.CTCounterWidget());
      }
    }
    // transparent, never SetVisible(false): a hidden virtual list lost its items for good (load test 1, fault 5)
    game.SetOpacity(0.0);
    inkWidgetRef.SetVisible(this.m_detailsPanel, false);
    this.m_buttonHintsController.RemoveButtonHint(n"track");  // it would track a quest that is not on screen
  } else if this.m_ctShown {
    this.m_ctShown = false;
    game.SetOpacity(1.0);
    inkWidgetRef.SetVisible(this.m_detailsPanel, this.m_ctPaneWas);
    this.UpdateTrackingInputHint();
    this.SetCursorOverWidget(game);  // the focus frame would stay on our tab
  }
  if IsDefined(this.m_ctList) {
    this.m_ctList.Root().SetVisible(on);
    if !on {
      this.m_ctList.SetHovered(-1);  // the mouse is no longer over our rows
    }
  }
  if IsDefined(this.m_ctView) {
    this.m_ctView.Root().SetVisible(on);
  }
  if on {
    this.CTRefresh();
  }
}

@addMethod(questLogGameController)
private func CTShowPane() {
  if !IsDefined(this.m_ctList) || !IsDefined(this.m_ctView) {
    return;
  }
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if !IsDefined(system) || !system.HasCommitted() {
    this.m_ctView.ShowMessage("No completion figures yet");
    return;
  }
  let row = this.m_ctList.Hovered();
  if row < 0 {
    row = this.m_ctList.Selected();
  }
  let cat = this.m_ctList.CategoryOf(row);
  if cat >= 0 {
    this.m_ctView.ShowCategory(system.Committed(), cat);
  } else {
    this.m_ctView.ShowFigures(system.Committed());
  }
}

// Mouse: hover shows that category in the pane, a click keeps it selected. Keyboard and pad reach the tab (A/D) but not the
// rows: no up/down navigation action name appears in the reference scripts to hook, so none is faked.
@addMethod(questLogGameController)
protected cb func OnCTRowOver(e: ref<inkPointerEvent>) -> Bool {
  if IsDefined(this.m_ctList) {
    this.m_ctList.SetHovered(this.m_ctList.RowOf(e.GetTarget()));
    this.CTShowPane();
  }
  return true;
}

@addMethod(questLogGameController)
protected cb func OnCTRowOut(e: ref<inkPointerEvent>) -> Bool {
  if IsDefined(this.m_ctList) {
    this.m_ctList.SetHovered(-1);
    this.CTShowPane();
  }
  return true;
}

// A click seen by OnReleaseInput. Registered on the row itself it never arrived (load test ct-rowclick121-A2, 25 Dec 2026). row
// is the event's target; when that is not a row, the one under the mouse counts.
@addMethod(questLogGameController)
private func CTClickRow(row: Int32) {
  if row < 0 {
    row = this.m_ctList.Hovered();
  }
  if row < 0 {
    return;
  }
  this.m_ctList.SetSelected(this.m_ctList.Selected() == row ? -1 : row);  // a second click clears it
  this.CTShowPane();
}

// ---- the figures ----

// Called by CompletionSystem whenever the committed figures change, and when the tab is spawned.
@addMethod(questLogGameController)
public func CTRefresh() {
  if !IsDefined(this.m_ctTabCtrl) {
    return;
  }
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if !IsDefined(system) {
    return;
  }
  let show = system.ShowInJournal();
  this.m_ctTabWidget.SetVisible(show);
  this.CTSay("CTRefresh: show " + ToString(show) + ", committed " + ToString(system.HasCommitted()));
  if !show {
    return;
  }
  // before the Lua side has counted there are no figures: the tab stays, with no text, and the pane says so
  let f = system.Committed();
  this.m_ctTabCtrl.CTSetText(system.HasCommitted() ? CompletionFormat.PercentText(f.overall.pct10) : "");
  if IsDefined(this.m_ctList) {
    this.m_ctList.Show(f);
  }
  this.CTShowPane();
}
