// A completion tab in the journal's quest filter row, as in the Nexus edition (JournalTab.reds), minus its CompletionSystem: the
// count is taken here, from the journal, each time the tab is selected. The tab is the game's own 'filterButton' item, spawned
// into m_filtersList after the four filters and entered in m_filters, so the A/D cycle reaches it and a click selects it like
// the others. While it is the active filter the quest list and the right-hand pane are replaced by our rows and pane.
// Nothing here needs Codeware: every call is on a class from the game's own scripts (questLog.script).

@addField(questLogGameController)
private let m_ctlTabCtrl: wref<QuestListFilterButtonController>;

@addField(questLogGameController)
private let m_ctlList: ref<CTLCategoryList>;

@addField(questLogGameController)
private let m_ctlView: ref<CTLDetailsView>;

@addField(questLogGameController)
private let m_ctlFigures: ref<CTLFigures>;

@addField(questLogGameController)
private let m_ctlOn: Bool;

@addField(questLogGameController)
private let m_ctlShown: Bool;

@addField(questLogGameController)
private let m_ctlPaneWas: Bool;

// The button's counter is a text widget of its own; SetCounter(Int32) can only print a number, so the % goes in directly.
@addMethod(QuestListFilterButtonController)
public func CTLSetText(text: String) {
  inkTextRef.SetText(this.m_counter, text);
}

@wrapMethod(questLogGameController)
protected cb func OnInitialize() -> Bool {
  let result = wrappedMethod();
  // queued after the game's four filter buttons, so it is laid out and cycled after them
  this.AsyncSpawnFromLocal(inkWidgetRef.Get(this.m_filtersList), n"filterButton", this, n"OnCTLTabSpawned");
  return result;
}

// As OnFilterButtonSpawned (questLog.script) does for the game's filters, minus the counting.
@addMethod(questLogGameController)
protected cb func OnCTLTabSpawned(widget: ref<inkWidget>, userData: ref<IScriptable>) -> Bool {
  let ctrl = widget.GetController() as QuestListFilterButtonController;
  if !IsDefined(ctrl) {
    return true;
  }
  ArrayPush(this.m_filters, ctrl);
  widget.SetHAlign(inkEHorizontalAlign.Left);
  widget.SetVAlign(inkEVerticalAlign.Top);
  widget.RegisterToCallback(n"OnRelease", this, n"OnFilterReleased");
  ctrl.SetData(QuestListItemType.Finished);  // the icon of the completed-quests filter
  ctrl.SetCounter(1);
  // our tab reports the All type, so the game's own filter code leaves the quest list as the All filter shows it; CTLShow then
  // hides that list behind our rows
  ctrl.m_filterType = QuestListItemType.All;
  this.m_ctlTabCtrl = ctrl;
  this.CTLCountNow();
  return true;
}

// ---- noticing which filter is active: after the game's own code has chosen ----

@wrapMethod(questLogGameController)
protected cb func OnFilterReleased(evt: ref<inkPointerEvent>) -> Bool {
  let result = wrappedMethod(evt);
  this.CTLSync();
  return result;
}

@wrapMethod(questLogGameController)
private func NavigateCustomFilters(option: ECustomFilterDPadNavigationOption) {
  wrappedMethod(option);
  this.CTLSync();
}

// The game shows the selected quest in its pane whenever a quest is selected or hovered; keep our pane over it.
@wrapMethod(questLogGameController)
protected cb func OnQuestListItemSelected(e: ref<QuestlListItemSelected>) -> Bool {
  let result = wrappedMethod(e);
  if this.m_ctlOn {
    this.CTLShow(true);
  }
  return result;
}

@wrapMethod(questLogGameController)
protected cb func OnQuestlListItemDelayedHover(evt: ref<QuestlListItemDelayedHover>) -> Bool {
  let result = wrappedMethod(evt);
  if this.m_ctlOn {
    this.CTLShow(true);
  }
  return result;
}

// 'track' would toggle the tracking of a quest that is not on screen; up and down move the highlight over our rows.
@wrapMethod(questLogGameController)
protected cb func OnReleaseInput(e: ref<inkPointerEvent>) -> Bool {
  if this.m_ctlOn {
    if e.IsAction(n"track") {
      e.Handle();
    } else if e.IsAction(n"navigate_down") || e.IsAction(n"down_button") {
      e.Handle();
      e.Consume();
      this.m_ctlList.Move(1);
      this.CTLShowPane();
    } else if e.IsAction(n"navigate_up") || e.IsAction(n"up_button") {
      e.Handle();
      e.Consume();
      this.m_ctlList.Move(-1);
      this.CTLShowPane();
    }
  }
  return wrappedMethod(e);
}

@addMethod(questLogGameController)
private func CTLSync() {
  let on = IsDefined(this.m_ctlTabCtrl) && this.m_activeFilter == this.m_ctlTabCtrl;
  if on && !this.m_ctlOn {
    this.CTLCountNow();  // the tab was just selected: a fresh count
  }
  this.m_ctlOn = on;
  this.CTLShow(on);
}

// The figures, taken from this game's journal now, and the % on the tab button.
@addMethod(questLogGameController)
private func CTLCountNow() {
  this.m_ctlFigures = CTLCount.Run(GameInstance.GetJournalManager((this.GetPlayerControlledObject() as GameObject).GetGame()));
  if IsDefined(this.m_ctlTabCtrl) {
    this.m_ctlTabCtrl.CTLSetText(CTLFormat.PercentText(CTLFormat.Pct10(this.m_ctlFigures.overall)));
  }
}

// ---- our rows and pane, in the places of the game's list and pane ----

// Our rows and pane hang on the screen's root, at the places the game's own list and pane occupy on the 3840 x 2160 canvas:
// rows 351 from the left, 420 down, 1420 wide; pane 1965 from the left, 300 down, 1605 wide (measured for the Nexus edition).
@addMethod(questLogGameController)
private func CTLBuild() {
  if IsDefined(this.m_ctlList) && IsDefined(this.m_ctlView) {
    return;
  }
  let root = this.GetRootCompoundWidget();
  if !IsDefined(root) {
    return;
  }
  let list = CTLCategoryList.Create(1420.0);
  let listRoot = list.Root();
  listRoot.SetAnchor(inkEAnchor.TopLeft);
  listRoot.SetMargin(new inkMargin(351.0, 420.0, 0.0, 0.0));
  listRoot.Reparent(root);
  let hits = list.Hits();
  let i = 0;
  while i < ArraySize(hits) {
    hits[i].RegisterToCallback(n"OnHoverOver", this, n"OnCTLRowOver");
    hits[i].RegisterToCallback(n"OnHoverOut", this, n"OnCTLRowOut");
    hits[i].RegisterToCallback(n"OnRelease", this, n"OnCTLRowRelease");
    i += 1;
  }
  let view = CTLDetailsView.Create(1605.0);
  let viewRoot = view.Root();
  viewRoot.SetAnchor(inkEAnchor.TopLeft);
  viewRoot.SetMargin(new inkMargin(1965.0, 300.0, 0.0, 0.0));
  viewRoot.Reparent(root);
  this.m_ctlList = list;
  this.m_ctlView = view;
}

@addMethod(questLogGameController)
private func CTLShow(on: Bool) {
  let game = inkWidgetRef.Get(this.m_virtualList);
  if on {
    this.CTLBuild();
    if !IsDefined(this.m_ctlList) || !IsDefined(this.m_ctlView) {
      return;  // the layout was not as expected: leave the game's own list showing
    }
    if !this.m_ctlShown {
      this.m_ctlPaneWas = inkWidgetRef.IsVisible(this.m_detailsPanel);
      this.m_ctlShown = true;
    }
    // transparent, never SetVisible(false): a hidden virtual list lost its items for good (Nexus edition, load test 1)
    game.SetOpacity(0.0);
    inkWidgetRef.SetVisible(this.m_detailsPanel, false);
    this.m_buttonHintsController.RemoveButtonHint(n"track");
  } else if this.m_ctlShown {
    this.m_ctlShown = false;
    game.SetOpacity(1.0);
    inkWidgetRef.SetVisible(this.m_detailsPanel, this.m_ctlPaneWas);
    this.UpdateTrackingInputHint();
    this.SetCursorOverWidget(game);
  }
  if IsDefined(this.m_ctlList) {
    this.m_ctlList.Root().SetVisible(on);
  }
  if IsDefined(this.m_ctlView) {
    this.m_ctlView.Root().SetVisible(on);
  }
  if on {
    if IsDefined(this.m_ctlList) && IsDefined(this.m_ctlFigures) {
      this.m_ctlList.Show(this.m_ctlFigures);
    }
    this.CTLShowPane();
  }
}

@addMethod(questLogGameController)
private func CTLShowPane() {
  if !IsDefined(this.m_ctlList) || !IsDefined(this.m_ctlView) {
    return;
  }
  if !IsDefined(this.m_ctlFigures) {
    this.m_ctlView.ShowMessage("No completion figures yet");
    return;
  }
  let row = this.m_ctlList.Hovered();
  if row < 0 {
    row = this.m_ctlList.Selected();
  }
  this.m_ctlView.Show(this.m_ctlFigures, this.m_ctlList.CategoryOf(row));
}

// Mouse: hover shows that category in the pane, a click keeps it selected, a second click clears it.
@addMethod(questLogGameController)
protected cb func OnCTLRowOver(e: ref<inkPointerEvent>) -> Bool {
  if IsDefined(this.m_ctlList) {
    this.m_ctlList.SetHovered(this.m_ctlList.RowOf(e.GetTarget()));
    this.CTLShowPane();
  }
  return true;
}

@addMethod(questLogGameController)
protected cb func OnCTLRowOut(e: ref<inkPointerEvent>) -> Bool {
  if IsDefined(this.m_ctlList) {
    this.m_ctlList.SetHovered(-1);
    this.CTLShowPane();
  }
  return true;
}

@addMethod(questLogGameController)
protected cb func OnCTLRowRelease(e: ref<inkPointerEvent>) -> Bool {
  if IsDefined(this.m_ctlList) && (e.IsAction(n"click") || e.IsAction(n"tap")) {
    let row = this.m_ctlList.RowOf(e.GetTarget());
    this.m_ctlList.SetSelected(this.m_ctlList.Selected() == row ? -1 : row);
    this.CTLShowPane();
  }
  return true;
}
