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

// The three panels (docs/mission-panels.md): 1 the categories with the missions of the one picked beside them, 2 those missions
// with the game's own mission page beside them, 3 that page.
@addField(questLogGameController)
private let m_ctStep: Int32;

@addField(questLogGameController)
private let m_ctMissions: ref<CTMissionList>;

@addField(questLogGameController)
private let m_ctCat: Int32;  // the category steps 2 and 3 are in

@addField(questLogGameController)
private let m_ctFrame: wref<inkWidget>;  // round the page while it has the focus

@addField(questLogGameController)
private let m_ctShield: wref<inkWidget>;  // over the page while it has not

@addField(questLogGameController)
private let m_ctGameQuest: wref<JournalQuest>;  // the quest the game itself had selected, put back when our page goes

@addField(questLogGameController)
private let m_ctByKeys: Bool;  // the last move was by keys or pad: the select button means the marked row, wherever the cursor is
@addField(questLogGameController)
private let m_ctFresh: Bool;  // the cursor has not moved since our tab opened: a row under it came to the cursor
@addField(questLogGameController)
private let m_ctUnder: Int32;  // the category row under the mouse, also when it slid there; -1 for none

@addField(questLogGameController)
private let m_ctStick: Float;  // the right stick's travel towards the next line

@addField(questLogGameController)
private let m_ctOverPage: Bool;  // the mouse is over the shield

@addField(questLogGameController)
private let m_ctRefuse: Bool;  // the last key or click came before the page had the focus: it must not track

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

// The page's 'Open map' link, which the game shows for a finished quest too.
@addMethod(QuestDetailsPanelController)
public func CTShowMapLinks(show: Bool) {
  inkWidgetRef.SetVisible(this.m_mapLinksContainer, show);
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

// After a move by keys the select button is for the marked row (OnReleaseInput), although the game's focus frame may be on a
// filter button by then (load test ct-panels1-A1, 29 Dec 2026).
@wrapMethod(questLogGameController)
protected cb func OnFilterReleased(evt: ref<inkPointerEvent>) -> Bool {
  if this.m_ctOn && this.m_ctByKeys && (evt.IsAction(n"click") || evt.IsAction(n"tap")) {
    return true;
  }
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

// 'track' and the map keys act on the quest the game last displayed (questLog.script 333-366) unless the event is already handled.
// Under our tab that is a quest on screen only on the page of step 3, so elsewhere the keys are taken first.
// D39: up and down move the highlight over our rows, and scroll the page in step 3. The game's own lists take 'navigate_up' and
// 'navigate_down' (names in its script bundle; 'up_button' and 'down_button' are the other pair it has); the event is consumed,
// yet the game may still move its focus frame onto a filter button (OnFilterReleased above).
@wrapMethod(questLogGameController)
protected cb func OnReleaseInput(e: ref<inkPointerEvent>) -> Bool {
  if this.m_ctOn {
    let click = e.IsAction(n"click") || e.IsAction(n"tap");
    if click || e.IsAction(n"track") {
      // one press comes here once for each action bound to it: the others must not undo what its click decided
      this.m_ctRefuse = this.m_ctStep < 3;
    }
    if click {
      this.CTSayClick(e.GetTarget());
    }
    if !IsDefined(this.m_ctMissions) {
      // our widgets could not be built: the game's own list is on screen and keeps its keys
    } else if e.IsAction(n"track") || e.IsAction(n"toggle_map") || e.IsAction(n"open_map_link") {
      if !this.CTPageLive() {
        e.Handle();
      } else {
        this.m_listPanelHoverd = false;  // the game does not track while the mouse is over its list
      }
    } else if e.IsAction(n"open_codex_link") {
      if this.m_ctStep < 3 {
        e.Handle();
      }
    } else if e.IsAction(n"navigate_down") || e.IsAction(n"down_button") {
      e.Handle();
      e.Consume();
      if this.m_ctStep > 1 {
        this.CTMoveMission(1);
      } else {
        this.m_ctList.Move(1);
        this.CTMovedByKeys();
      }
    } else if e.IsAction(n"navigate_up") || e.IsAction(n"up_button") {
      e.Handle();
      e.Consume();
      if this.m_ctStep > 1 {
        this.CTMoveMission(-1);
      } else {
        this.m_ctList.Move(-1);
        this.CTMovedByKeys();
      }
    } else if click && !this.m_ctByKeys && this.CTIsFilterButton(e.GetTarget()) {
      // that button's own click
    } else if click && this.CTPadTakesMark(e.GetTarget()) {
      // nothing was marked: the first row is now
    } else if click && (this.m_ctStep > 1 || this.m_ctMissions.RowOf(e.GetTarget()) >= 0 || this.m_ctMissions.Hovered() >= 0) {
      this.CTClickMission(e.GetTarget());
    } else if e.IsAction(n"click") || e.IsAction(n"tap") {
      this.CTClickRow(this.m_ctList.RowOf(e.GetTarget()));
    }
  }
  return wrappedMethod(e);
}

// The pad's select with nothing of ours under its cursor means the marked row, as after a move by its buttons: until then it did
// nothing (test pad1, 31 Dec 2026). True when no row was marked: the press then marks the first and is used up.
@addMethod(questLogGameController)
private func CTPadTakesMark(target: wref<inkWidget>) -> Bool {
  if this.m_ctByKeys || this.m_ctStep == 3 || this.m_ctOverPage || !this.CTOnPad() {
    return false;
  }
  if this.m_ctList.RowOf(target) >= 0 || this.m_ctList.Hovered() >= 0 {
    return false;
  }
  if this.m_ctMissions.LineOf(this.m_ctMissions.RowOf(target)) >= 0 || this.m_ctMissions.LineOf(this.m_ctMissions.Hovered()) >= 0 {
    return false;
  }
  this.m_ctByKeys = true;
  if this.m_ctStep == 1 && this.m_ctList.Selected() < 0 {
    this.m_ctList.Move(1);
    this.CTMovedByKeys();
    return true;
  }
  return false;
}

@addMethod(questLogGameController)
private func CTOnPad() -> Bool {
  let player = this.GetPlayerControlledObject() as GameObject;
  return IsDefined(player) && player.PlayerLastUsedPad();
}

// The game moves its own frame at each press of the pad's up and down, and finds only the filter buttons: it is put round our mark.
// Not for keys, where it would drag the mouse pointer along.
@addMethod(questLogGameController)
private func CTFrameToMark() {
  if !this.m_ctOn || !this.m_ctByKeys || this.m_ctStep == 3 || !this.CTOnPad() {
    return;
  }
  let hit = this.m_ctStep == 1 ? this.m_ctList.MarkedHit() : this.m_ctMissions.MarkedHit();
  if IsDefined(hit) {
    this.SetCursorOverWidget(hit);
  }
}

// The panels have stopped: until then their rows were somewhere else.
@addMethod(questLogGameController)
protected cb func OnCTSlid(proxy: ref<inkAnimProxy>) -> Bool {
  this.CTFrameToMark();
  return true;
}

@addMethod(questLogGameController)
private func CTIsFilterButton(target: wref<inkWidget>) -> Bool {
  return IsDefined(target) && IsDefined(target.GetController() as QuestListFilterButtonController);
}

// What a click was, for the diagnostic ring.
@addMethod(questLogGameController)
private func CTSayClick(target: wref<inkWidget>) {
  let name = IsDefined(target) ? NameToString(target.GetName()) : "none";
  let ctrl = IsDefined(target) && IsDefined(target.GetController()) ? NameToString(target.GetController().GetClassName()) : "none";
  this.CTSay("click: step " + IntToString(this.m_ctStep) + ", keys " + ToString(this.m_ctByKeys) + ", target " + name + " / " + ctrl
    + ", mission row " + IntToString(this.m_ctMissions.Hovered()) + ", over page " + ToString(this.m_ctOverPage));
}

// An objective on the page tracks itself when clicked, whatever lies over it, and the track key asks by the same event. Refused
// unless an open mission's page had the focus when the key or click came; the click then only goes to the page.
@wrapMethod(questLogGameController)
protected cb func OnRequestChangeTrackedObjective(e: ref<RequestChangeTrackedObjective>) -> Bool {
  this.CTSay("track request: step " + IntToString(this.m_ctStep) + ", refuse " + ToString(this.m_ctRefuse));
  if this.CTRefusesTracking() {
    return true;
  }
  return wrappedMethod(e);
}

@addMethod(questLogGameController)
private func CTRefusesTracking() -> Bool {
  if !this.m_ctOn || !IsDefined(this.m_ctMissions) || (this.CTPageLive() && !this.m_ctRefuse) {
    return false;
  }
  if this.m_ctStep == 2 {
    this.CTGoTo(3);
  }
  return true;
}

// The wheel and the pad's right stick scroll the missions, beside the categories as well. The game's handler for these events
// is empty (questLog.script 109). On the page the game's own scrolling has them.
@wrapMethod(questLogGameController)
protected cb func OnAxisInput(evt: ref<inkPointerEvent>) -> Bool {
  let result = wrappedMethod(evt);
  let mouse = evt.IsAction(n"mouse_x") || evt.IsAction(n"mouse_y");
  let stick = evt.IsAction(n"left_stick_x") || evt.IsAction(n"left_stick_y");
  let moved = (mouse && evt.GetAxisData() != 0.0) || (stick && AbsF(evt.GetAxisData()) > 0.2);
  if moved {
    this.m_ctFresh = false;
  }
  if moved && this.m_ctByKeys {
    this.m_ctByKeys = false;  // the cursor is in use again
    this.CTPointerBack();
  }
  if this.m_ctOn && this.m_ctStep < 3 && IsDefined(this.m_ctMissions) {
    let by = evt.GetAxisData();
    if evt.IsAction(n"mouse_wheel") {
      if by != 0.0 {
        this.m_ctByKeys = false;
        this.m_ctMissions.Scroll(by > 0.0 ? -3 : 3);
        this.CTFollowMouse();
      }
    } else if evt.IsAction(n"right_stick_y") {
      this.m_ctStick -= by * 0.15;
      if AbsF(this.m_ctStick) >= 1.0 {
        this.m_ctMissions.Scroll(this.m_ctStick > 0.0 ? 1 : -1);
        this.m_ctStick = 0.0;
      }
    }
  }
  return result;
}

// The cursor is in use again: select means what is under it, not the row the keys marked, so that row is marked now. While the keys
// had their turn the panels may have slid under it (load test modio-ctl-19, 30 Dec 2026).
@addMethod(questLogGameController)
private func CTPointerBack() {
  if !this.m_ctOn || !IsDefined(this.m_ctList) || !IsDefined(this.m_ctMissions) {
    return;
  }
  if this.m_ctStep == 1 && this.m_ctUnder >= 0 {
    this.m_ctList.SetHovered(this.m_ctUnder);
    this.m_ctList.SetSelected(this.m_ctUnder);
    this.CTShowPane();
  }
  this.CTFollowMouse();
}

// The wheel moves the missions under a mouse that stays where it is: no hover event comes, so the row's new mission is taken here.
@addMethod(questLogGameController)
private func CTFollowMouse() {
  let line = this.m_ctMissions.LineOf(this.m_ctMissions.Hovered());
  if this.m_ctStep == 2 && line >= 0 {
    this.m_ctMissions.SetCurrentLine(line);
    this.CTShowPage();
  }
}

// Back goes one panel back; from the categories it closes the journal as before. The game's perks screen steps back the same
// way (perksMain.script 149): nothing but this handler asks for the hub to close.
@wrapMethod(questLogGameController)
protected cb func OnBack(userData: ref<IScriptable>) -> Bool {
  let result = false;
  if this.m_ctOn && this.m_ctStep > 1 {
    this.CTGoTo(this.m_ctStep - 1);
    this.PlaySound(n"Button", n"OnPress");
  } else {
    result = wrappedMethod(userData);
  }
  return result;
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
    if this.m_ctStep > 1 && IsDefined(this.m_ctMissions) && this.m_questData != this.m_ctMissions.CurrentQuest() {
      this.m_ctGameQuest = this.m_questData;  // the game selected one of its own meanwhile
    }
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
  this.CTBuildMissions(root);
}

// The missions stand where the pane does in step 1 and take the categories' place after it. Shield and frame lie over the
// game's page, which keeps its own place: 1965 from the left, 300 down.
@addMethod(questLogGameController)
private func CTBuildMissions(root: ref<inkCompoundWidget>) {
  let shield = CTStyle.Rect(root, n"ctPageShield", n"MainColors.FaintBlue", 0.01);
  CTStyle.Place(shield, 1965.0, 300.0, 1605.0, 1640.0);
  shield.SetInteractive(true);
  shield.SetVisible(false);
  shield.RegisterToCallback(n"OnHoverOver", this, n"OnCTPageOver");
  shield.RegisterToCallback(n"OnHoverOut", this, n"OnCTPageOut");
  let frame = new inkCanvas();
  frame.SetName(n"ctPageFrame");
  frame.SetAnchor(inkEAnchor.TopLeft);
  frame.SetInteractive(false);
  CTStyle.Place(frame, 1945.0, 280.0, 1645.0, 1680.0);
  frame.Reparent(root);
  CTStyle.Place(CTStyle.Rect(frame, n"top", n"MainColors.Blue", 1.0), 0.0, 0.0, 1645.0, 4.0);
  CTStyle.Place(CTStyle.Rect(frame, n"bottom", n"MainColors.Blue", 1.0), 0.0, 1676.0, 1645.0, 4.0);
  CTStyle.Place(CTStyle.Rect(frame, n"left", n"MainColors.Blue", 1.0), 0.0, 0.0, 4.0, 1680.0);
  CTStyle.Place(CTStyle.Rect(frame, n"right", n"MainColors.Blue", 1.0), 1641.0, 0.0, 4.0, 1680.0);
  frame.SetVisible(false);
  let missions = CTMissionList.Create(1420.0);
  let missionRoot = missions.Root();
  missionRoot.SetAnchor(inkEAnchor.TopLeft);
  missionRoot.SetMargin(new inkMargin(1965.0, 420.0, 0.0, 0.0));
  missionRoot.Reparent(root);
  missionRoot.SetVisible(false);
  let hits = missions.Hits();
  let i = 0;
  while i < ArraySize(hits) {
    hits[i].RegisterToCallback(n"OnHoverOver", this, n"OnCTMissionOver");
    hits[i].RegisterToCallback(n"OnHoverOut", this, n"OnCTMissionOut");
    i += 1;
  }
  this.m_ctShield = shield;
  this.m_ctFrame = frame;
  this.m_ctMissions = missions;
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
      this.m_ctStep = 1;
      this.m_ctUnder = -1;
      this.m_ctFresh = true;
      this.m_buttonHintsController.AddButtonHint(n"click", GetLocalizedText("UI-UserActions-Select"));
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
    this.CTReset();
    this.m_buttonHintsController.RemoveButtonHint(n"click");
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
  if !IsDefined(this.m_ctList) || !IsDefined(this.m_ctView) || !IsDefined(this.m_ctMissions) || !this.m_ctOn {
    return;
  }
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if !IsDefined(system) || !system.HasCommitted() {
    this.m_ctView.ShowMessage("No completion figures yet");
    return;
  }
  let journal = GameInstance.GetJournalManager(this.m_game);
  if this.m_ctStep > 1 {
    this.m_ctMissions.Show(system.Committed(), this.m_ctCat, journal);
    this.m_ctView.Root().SetVisible(false);
    this.CTShowPage();
    return;
  }
  let row = this.m_ctList.Hovered();
  if row < 0 {
    row = this.m_ctList.Selected();
  }
  let cat = this.m_ctList.CategoryOf(row);
  if cat >= 0 {
    this.m_ctMissions.Show(system.Committed(), cat, journal);
    this.m_ctMissions.SetCurrentLine(-1);
  } else {
    this.m_ctView.ShowFigures(system.Committed());
  }
  this.m_ctMissions.Root().SetVisible(cat >= 0);
  this.m_ctView.Root().SetVisible(cat < 0);
  this.CTApply();
}

// ---- step 1: the categories ----

// Mouse: a category stays picked when the mouse leaves its row, so the way across to its missions does not lose them.
@addMethod(questLogGameController)
protected cb func OnCTRowOver(e: ref<inkPointerEvent>) -> Bool {
  if IsDefined(this.m_ctList) && this.m_ctStep == 1 {
    let row = this.m_ctList.RowOf(e.GetTarget());
    this.m_ctUnder = row;
    if this.m_ctByKeys {
      return true;  // the row came to the mouse, not the mouse to the row
    }
    this.m_ctList.SetHovered(row);
    this.m_ctList.SetSelected(row);
    this.CTShowPane();
    if this.m_ctFresh && this.CTOnPad() {
      this.CTMovedByKeys();  // the frame was left round the game's whole list as our tab closed
    }
  }
  return true;
}

@addMethod(questLogGameController)
protected cb func OnCTRowOut(e: ref<inkPointerEvent>) -> Bool {
  if IsDefined(this.m_ctList) {
    this.m_ctUnder = -1;
    this.m_ctList.SetHovered(-1);
    if this.m_ctStep == 1 {
      this.CTShowPane();
    }
  }
  return true;
}

@addMethod(questLogGameController)
private func CTMovedByKeys() {
  this.m_ctByKeys = true;
  this.m_ctList.SetHovered(-1);  // a mouse left resting on a row must not outweigh the keys
  this.CTShowPane();
  this.CTFrameToMark();
}

// A click seen by OnReleaseInput. Registered on the row itself it never arrived (load test ct-rowclick121-A2, 25 Dec 2026). row
// is the event's target; when that is not a row, the one under the mouse counts. After a move by
// keys the marked row counts, wherever the cursor was left.
@addMethod(questLogGameController)
private func CTClickRow(row: Int32) {
  if this.m_ctByKeys && this.m_ctList.Selected() >= 0 {
    row = this.m_ctList.Selected();
  } else if row < 0 {
    row = this.m_ctList.Hovered();
  }
  if row < 0 || this.CTOpenCategory(row) {
    return;
  }
  this.m_ctList.SetSelected(row);  // nothing to go into: the row stays picked
  this.CTShowPane();
}

// Into the missions of this row's category. False when it has none the player has met.
@addMethod(questLogGameController)
private func CTOpenCategory(row: Int32) -> Bool {
  let cat = this.m_ctList.CategoryOf(row);
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if cat < 0 || !IsDefined(system) || !system.HasCommitted() {
    return false;
  }
  let figures = system.Committed();
  if figures.missions[cat].Count() == 0 {
    return false;
  }
  this.m_ctList.SetSelected(row);
  this.m_ctCat = cat;
  this.CTGoTo(2);
  return true;
}

// ---- steps 2 and 3: the missions, and the game's page of the current one ----

@addMethod(questLogGameController)
protected cb func OnCTMissionOver(e: ref<inkPointerEvent>) -> Bool {
  if !IsDefined(this.m_ctMissions) {
    return true;
  }
  let row = this.m_ctMissions.RowOf(e.GetTarget());
  this.m_ctMissions.SetHovered(row);
  if this.m_ctStep == 2 && !this.m_ctByKeys {
    this.m_ctMissions.SetCurrentLine(this.m_ctMissions.LineOf(row));
    this.CTShowPage();
  }
  return true;
}

@addMethod(questLogGameController)
protected cb func OnCTMissionOut(e: ref<inkPointerEvent>) -> Bool {
  // the next row may have reported the mouse already
  if IsDefined(this.m_ctMissions) && this.m_ctMissions.RowOf(e.GetTarget()) == this.m_ctMissions.Hovered() {
    this.m_ctMissions.SetHovered(-1);
  }
  return true;
}

@addMethod(questLogGameController)
protected cb func OnCTPageOver(e: ref<inkPointerEvent>) -> Bool {
  this.m_ctOverPage = true;
  return true;
}

@addMethod(questLogGameController)
protected cb func OnCTPageOut(e: ref<inkPointerEvent>) -> Bool {
  this.m_ctOverPage = false;
  return true;
}

@addMethod(questLogGameController)
private func CTMoveMission(delta: Int32) {
  this.m_ctByKeys = true;
  if this.m_ctStep == 2 {
    this.m_ctMissions.Move(delta);
    this.CTShowPage();
    this.CTFrameToMark();
    return;
  }
  let scroll = this.m_detailsPanelCtrl.m_scrollContainerCtrl;
  if IsDefined(scroll) {
    scroll.SetScrollPosition(ClampF(scroll.GetScrollPosition() + Cast<Float>(delta) * 0.1, 0.0, 1.0));
  }
}

// A mission goes to its page, from the list beside the categories by way of the category. Off the rows, a click on the page or the
// select button after a move by keys goes to the current mission's. At step 2 the click's target was none of our widgets (load
// test ct-panels1-A1, 29 Dec 2026), so what the hover events said counts.
@addMethod(questLogGameController)
private func CTClickMission(target: wref<inkWidget>) {
  let line = this.m_ctMissions.LineOf(this.m_ctMissions.RowOf(target));
  if line < 0 && !this.m_ctByKeys {
    line = this.m_ctMissions.LineOf(this.m_ctMissions.Hovered());
  }
  if this.m_ctByKeys && this.m_ctStep < 3 {
    line = -1;  // the marked mission, not the one the cursor was left on
  }
  if this.m_ctStep == 1 {
    this.m_ctMissions.SetCurrentLine(line);
    this.CTOpenCategory(this.m_ctList.Selected());  // keeps it, being the same category
    return;
  }
  if line >= 0 {
    this.m_ctMissions.SetCurrentLine(line);
    this.CTGoTo(3);
  } else if this.m_ctStep == 2 && (this.m_ctByKeys || this.m_ctOverPage) {
    this.CTGoTo(3);
  }
}

@addMethod(questLogGameController)
private func CTGoTo(step: Int32) {
  let was = this.m_ctStep;
  this.m_ctStep = step;
  if this.CTOnPad() {
    this.m_ctByKeys = true;  // the mark leads from here, until the stick moves the cursor
  }
  if step != 2 {
    this.m_ctOverPage = false;  // the shield goes from under the mouse
  }
  if was == 1 && step > 1 {
    this.m_ctGameQuest = this.m_questData;
    this.m_ctList.SetHovered(-1);
  }
  if step == 1 {
    this.CTGiveBackPage();
    this.m_ctList.Root().SetOpacity(1.0);
  }
  if was == 1 || step == 1 {
    this.CTSlide(this.m_ctList.Root(), step == 1 ? 351.0 : -2100.0);
    this.CTSlide(this.m_ctMissions.Root(), step == 1 ? 1965.0 : 351.0);
  }
  this.CTShowPane();
  if this.m_ctByKeys && step == 3 {
    this.SetCursorOverWidget(inkWidgetRef.Get(this.m_detailsPanel));
  } else if was == 3 && step == 2 {
    this.CTFrameToMark();  // nothing slides here
  }
}

// A quarter of a second to this distance from the left, from wherever the panel is. One that leaves is then made transparent: a very
// wide screen shows what is beside the 3840 canvas.
@addMethod(questLogGameController)
private func CTSlide(panel: ref<inkWidget>, left: Float) {
  panel.StopAllAnimations();
  let from = panel.GetMargin();
  let move = new inkAnimMargin();
  move.SetStartMargin(from);
  move.SetEndMargin(new inkMargin(left, from.top, 0.0, 0.0));
  move.SetDuration(0.25);
  move.SetType(inkanimInterpolationType.Quadratic);
  move.SetMode(inkanimInterpolationMode.EasyOut);
  let slide = new inkAnimDef();
  slide.AddInterpolator(move);
  if left < 0.0 {
    let fade = new inkAnimTransparency();
    fade.SetStartTransparency(1.0);
    fade.SetEndTransparency(0.0);
    fade.SetStartDelay(0.25);
    fade.SetDuration(0.05);
    slide.AddInterpolator(fade);
  }
  let proxy = panel.PlayAnimation(slide);
  if left >= 0.0 {
    proxy.RegisterToCallback(inkanimEventType.OnFinish, this, n"OnCTSlid");
  }
}

// The game's page, filled by the game's own code for the current mission. That code also makes it the quest its track key acts on.
@addMethod(questLogGameController)
private func CTShowPage() {
  if !this.m_ctMissions.HasCurrent() {
    this.m_ctMissions.Move(1);  // the first one
  }
  let quest = this.m_ctMissions.CurrentQuest();
  if IsDefined(quest) {
    this.m_questData = quest;
    this.DisplayQuestData(quest, false);
  }
  this.CTApply();
}

@addMethod(questLogGameController)
private func CTGiveBackPage() {
  this.m_detailsPanelCtrl.CTShowMapLinks(true);
  this.m_questData = this.m_ctGameQuest;
  if IsDefined(this.m_ctGameQuest) {
    this.DisplayQuestData(this.m_ctGameQuest, true);
  }
}

// The page of an open mission has the focus: the only place for Track and Open map.
@addMethod(questLogGameController)
private func CTPageLive() -> Bool {
  return this.m_ctStep == 3 && this.m_ctMissions.CurrentIsOpen();
}

// What each step shows; the panels' places are CTSlide's.
@addMethod(questLogGameController)
private func CTApply() {
  if this.m_ctStep > 1 {
    this.m_ctMissions.Root().SetVisible(true);
  }
  this.m_ctMissions.Root().SetOpacity(this.m_ctStep == 3 ? 0.6 : 1.0);
  this.m_ctShield.SetVisible(this.m_ctStep == 2);
  this.m_ctFrame.SetVisible(this.m_ctStep == 3);
  if this.m_ctStep > 1 {
    this.m_detailsPanelCtrl.CTShowMapLinks(this.CTPageLive());
  }
  inkWidgetRef.SetVisible(this.m_detailsPanel, this.m_ctStep > 1 && IsDefined(this.m_ctMissions.CurrentQuest()));
  this.CTHints();
}

@addMethod(questLogGameController)
private func CTHints() {
  if this.CTPageLive() {
    this.UpdateTrackingInputHint();
  } else {
    this.m_buttonHintsController.RemoveButtonHint(n"track");
  }
  this.m_buttonHintsController.AddButtonHint(n"back", GetLocalizedText(this.m_ctStep > 1 ? "UI-UserActions-NavigateBack" : "Common-Access-Close"));
}

// Leaving the tab: the next time starts at the categories, with none picked, and the game has its page and hints back.
@addMethod(questLogGameController)
private func CTReset() {
  if this.m_ctStep > 1 {
    this.CTGiveBackPage();
  }
  this.m_ctStep = 1;
  this.m_ctByKeys = false;
  this.m_ctUnder = -1;
  this.m_ctOverPage = false;
  this.m_ctMissions.SetHovered(-1);
  this.m_ctList.SetSelected(-1);
  let listRoot = this.m_ctList.Root();
  let missionRoot = this.m_ctMissions.Root();
  listRoot.StopAllAnimations();
  listRoot.SetMargin(new inkMargin(351.0, 420.0, 0.0, 0.0));
  listRoot.SetOpacity(1.0);
  missionRoot.StopAllAnimations();
  missionRoot.SetMargin(new inkMargin(1965.0, 420.0, 0.0, 0.0));
  missionRoot.SetVisible(false);
  this.m_ctShield.SetVisible(false);
  this.m_ctFrame.SetVisible(false);
  this.m_buttonHintsController.AddButtonHint(n"back", GetLocalizedText("Common-Access-Close"));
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
