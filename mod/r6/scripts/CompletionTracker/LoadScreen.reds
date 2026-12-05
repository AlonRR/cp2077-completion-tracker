module CompletionTracker

// D7: a percentage chip at each load-save row's right, and a details panel at the screen's right for the selected save.
// Sidecars are read once when the menu opens (SidecarStore.Reload) and served from the cache; a row with none shows a dash.

@addField(LoadListItem)
private let m_ctChip: wref<inkText>;

@addField(LoadGameMenuGameController)
private let m_ctPanel: wref<inkText>;

@wrapMethod(LoadGameMenuGameController)
protected cb func OnInitialize() -> Bool {
  let result = wrappedMethod();
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.Reload();
    let panel = new inkText();
    panel.SetName(n"ctDetails");
    panel.SetFontFamily("base\\gameplay\\gui\\fonts\\raj\\raj.inkfontfamily");
    panel.SetFontStyle(n"Regular");
    panel.SetFontSize(42);
    panel.SetTintColor(new HDRColor(1.1761, 0.8809, 0.2, 1.0));
    panel.SetAnchor(inkEAnchor.CenterRight);
    panel.SetAnchorPoint(new Vector2(1.0, 0.5));
    panel.SetMargin(new inkMargin(0.0, 0.0, 80.0, 0.0));
    panel.Reparent(this.GetRootCompoundWidget());
    this.m_ctPanel = panel;
    store.SetPanel(panel, this);
  }
  return result;
}

@wrapMethod(LoadListItem)
public func SetMetadata(metadata: ref<SaveMetadataInfo>, isVisible: Bool, opt isEp1Enabled: Bool) {
  wrappedMethod(metadata, isVisible, isEp1Enabled);
  let store = SidecarStore.Get();
  if !IsDefined(store) {
    return;
  }
  if !IsDefined(this.m_ctChip) {
    let chip = new inkText();
    chip.SetName(n"ctChip");
    chip.SetFontFamily("base\\gameplay\\gui\\fonts\\raj\\raj.inkfontfamily");
    chip.SetFontStyle(n"Medium");
    chip.SetFontSize(48);
    chip.SetTintColor(new HDRColor(1.1761, 0.8809, 0.2, 1.0));
    chip.SetAnchor(inkEAnchor.CenterRight);
    chip.SetAnchorPoint(new Vector2(1.0, 0.5));
    // the anchor was ignored (4b: top-left); HAlign moves it right, VAlign is ignored (5: under "Version 2.5"), kept there (D17 (a))
    chip.SetHAlign(inkEHorizontalAlign.Right);
    chip.SetVAlign(inkEVerticalAlign.Center);
    chip.SetMargin(new inkMargin(0.0, 16.0, 24.0, 0.0));  // top 16: clear "Version 2.5" (load test 6)
    chip.Reparent(this.GetRootCompoundWidget());
    this.m_ctChip = chip;
  }
  let found = store.Lookup(metadata);
  let has = IsDefined(found) && IsDefined(found.figures);
  this.m_ctChip.SetText(CompletionFormat.ChipText(has, has ? found.figures.overall.pct10 : -1));
  this.m_ctChip.SetVisible(store.ShowOnLoadScreen());
}

// Polling the plugin rides a short fade on the panel: each finished fade asks for the result once, then fades again while
// the scan runs (OnFinish callbacks, as loadGameMenu.script uses them). The fade doubles as the "reading" cue.
@addMethod(LoadGameMenuGameController)
public func CTStartPoll() -> Bool {
  let panel = this.m_ctPanel;
  if !IsDefined(panel) {
    return false;
  }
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
    this.m_ctPanel.SetOpacity(1.0);
  }
  return true;
}

// Hover updates the details panel with the row's own save.
@wrapMethod(LoadListItem)
protected cb func OnHoverOver(evt: ref<inkPointerEvent>) -> Bool {
  let result = wrappedMethod(evt);
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.ShowFor(this.m_metadata);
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
      store.ShowFor(item.CTMetadata());
    }
  }
  return result;
}
