module CompletionTracker

// D35 and D36 (12 Dec 2026): each load-save row gets "Completion" and the % in its info line, after the place name, in the
// row's own label and value looks; the details panel is a themed, framed panel (DetailsPanel.reds). Sidecars are read once
// when the menu opens (SidecarStore.Reload) and served from the cache; a row with none shows nothing at all.

@addField(LoadListItem)
private let m_ctRow: wref<inkWidget>;

@addField(LoadListItem)
private let m_ctValue: wref<inkText>;

@addField(LoadGameMenuGameController)
private let m_ctPanel: ref<CTDetailsView>;

@wrapMethod(LoadGameMenuGameController)
protected cb func OnInitialize() -> Bool {
  let result = wrappedMethod();
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.Reload();
    // 490 wide, 20 from the right edge of the 3840-unit screen: its left edge (3330) stays right of the list's red rule (about
    // 3290). Row text size 34 (the place name is about 42, D16: the width left of the screen edge limits it), overall % 64.
    let panel = CTDetailsView.Create(490.0, 34, 64);
    let root = panel.Root();
    root.SetAnchor(inkEAnchor.CenterRight);
    root.SetAnchorPoint(new Vector2(1.0, 0.5));
    root.SetMargin(new inkMargin(0.0, 0.0, 20.0, 0.0));
    root.Reparent(this.GetRootCompoundWidget());
    this.m_ctPanel = panel;
    store.SetPanel(panel, this);
  }
  return result;
}

// The row is made once per list item: a horizontal pair (label, value) put into the place name's own container, right after
// the place name (m_type, the location, loadGameMenu.script line 1018). Its font style, size and colour are copied from the
// level label and the level value of the same row. Load tests 4b and 5 found anchors and alignment ignored on the row's
// root; a child of the info line's own container needs neither.
@addMethod(LoadListItem)
private func CTBuildRow() {
  if IsDefined(this.m_ctRow) {
    return;
  }
  let place = inkWidgetRef.Get(this.m_type);
  let labelSrc = inkWidgetRef.Get(this.m_characterLevelLabel) as inkText;
  let valueSrc = inkWidgetRef.Get(this.m_characterLevel) as inkText;
  if !IsDefined(place) || !IsDefined(labelSrc) || !IsDefined(valueSrc) {
    return;
  }
  let parent = place.GetParentWidget() as inkCompoundWidget;
  if !IsDefined(parent) {
    return;
  }
  let row = new inkHorizontalPanel();
  row.SetName(n"ctCompletion");
  row.SetFitToContent(true);
  row.SetMargin(new inkMargin(24.0, 0.0, 0.0, 0.0));
  let label = new inkText();
  label.SetName(n"ctLabel");
  label.SetFontFamily("base\\gameplay\\gui\\fonts\\raj\\raj.inkfontfamily");
  label.SetFontStyle(labelSrc.GetFontStyle());
  label.SetFontSize(labelSrc.GetFontSize());
  label.SetTintColor(labelSrc.GetTintColor());
  label.SetFitToContent(true);
  label.SetText("Completion");
  label.Reparent(row);
  let value = new inkText();
  value.SetName(n"ctValue");
  value.SetFontFamily("base\\gameplay\\gui\\fonts\\raj\\raj.inkfontfamily");
  value.SetFontStyle(valueSrc.GetFontStyle());
  value.SetFontSize(valueSrc.GetFontSize());
  value.SetTintColor(valueSrc.GetTintColor());
  value.SetFitToContent(true);
  value.SetMargin(new inkMargin(10.0, 0.0, 0.0, 0.0));
  value.Reparent(row);
  let index = parent.GetChildIndex(place);
  if index >= 0 {
    row.Reparent(parent, index + 1);
  } else {
    row.Reparent(parent);
  }
  this.m_ctRow = row;
  this.m_ctValue = value;
}

// Set from the row's own metadata. Called when the row is filled, and again when a figure arrives later (a hover that finds a
// sidecar, or the plugin's scan finishing): load test 1 had rows whose figures only the panel showed.
@addMethod(LoadListItem)
public func CTUpdateRow() {
  let store = SidecarStore.Get();
  if !IsDefined(store) {
    return;
  }
  this.CTBuildRow();
  if !IsDefined(this.m_ctRow) {
    return;
  }
  let found = store.Lookup(this.m_metadata);
  let has = IsDefined(found) && IsDefined(found.figures);
  let text = CompletionFormat.RowValueText(has, has ? found.figures.overall.pct10 : -1);
  this.m_ctValue.SetText(text);
  // no figures, the setting off, or a row without a place name (the game hides it): nothing shows, not even a dash
  this.m_ctRow.SetVisible(NotEquals(text, "") && store.ShowOnLoadScreen() && inkWidgetRef.IsVisible(this.m_type));
}

@wrapMethod(LoadListItem)
public func SetMetadata(metadata: ref<SaveMetadataInfo>, isVisible: Bool, opt isEp1Enabled: Bool) {
  wrappedMethod(metadata, isVisible, isEp1Enabled);
  this.CTUpdateRow();
}

// Polling the plugin rides a short fade on the panel: each finished fade asks for the result once, then fades again while
// the scan runs (OnFinish callbacks, as loadGameMenu.script uses them). The fade doubles as the "reading" cue.
@addMethod(LoadGameMenuGameController)
public func CTStartPoll() -> Bool {
  if !IsDefined(this.m_ctPanel) {
    return false;
  }
  let panel = this.m_ctPanel.Root();
  let def = new inkAnimDef();
  let fade = new inkAnimTransparency();
  fade.SetStartTransparency(1.0);
  fade.SetEndTransparency(0.55);
  fade.SetDuration(0.25);
  def.AddInterpolator(fade);
  let proxy = panel.PlayAnimation(def);
  if !IsDefined(proxy) {
    return false;
  }
  proxy.RegisterToCallback(inkanimEventType.OnFinish, this, n"OnCTPoll");
  return true;
}

@addMethod(LoadGameMenuGameController)
protected cb func OnCTPoll(proxy: ref<inkAnimProxy>) -> Bool {
  let store = SidecarStore.Get();
  if IsDefined(store) && store.PollTick() {
    if !this.CTStartPoll() {
      store.StopPolling();
    }
  } else if IsDefined(this.m_ctPanel) {
    this.m_ctPanel.Root().SetOpacity(1.0);
  }
  return true;
}

// Hover updates the details panel with the row's own save.
@wrapMethod(LoadListItem)
protected cb func OnHoverOver(evt: ref<inkPointerEvent>) -> Bool {
  let result = wrappedMethod(evt);
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.ShowFor(this.m_metadata, this);
  }
  return result;
}

// Keyboard and gamepad selection move focus without a pointer event; the button state still turns Hover. The event is
// defined on AnimatedListItemController (2.5 scripts, animatedListItem.script), so the wrap is there and narrows to a row.
@addMethod(LoadListItem)
public func CTMetadata() -> ref<SaveMetadataInfo> {
  return this.m_metadata;
}

@wrapMethod(AnimatedListItemController)
protected cb func OnButtonStateChanged(controller: wref<inkButtonController>, oldState: inkEButtonState, newState: inkEButtonState) -> Bool {
  let result = wrappedMethod(controller, oldState, newState);
  let item = this as LoadListItem;
  if IsDefined(item) && Equals(newState, inkEButtonState.Hover) {
    let store = SidecarStore.Get();
    if IsDefined(store) {
      store.ShowFor(item.CTMetadata(), item);
    }
  }
  return result;
}
