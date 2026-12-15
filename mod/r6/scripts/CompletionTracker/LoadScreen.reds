module CompletionTracker

// D35 and D36 (12 Dec 2026): each load-save row gets "Completion" and the % after the place name, in the place name's own
// text; the details panel is a themed, framed panel (DetailsPanel.reds). Sidecars are read once
// when the menu opens (SidecarStore.Reload) and served from the cache; a row with none shows nothing at all.

@addField(LoadListItem)
private let m_ctWrote: String;

@addField(LoadListItem)
private let m_ctBase: String;

@addField(LoadGameMenuGameController)
private let m_ctPanel: ref<CTDetailsView>;

@wrapMethod(LoadGameMenuGameController)
protected cb func OnInitialize() -> Bool {
  let result = wrappedMethod();
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.DiagScreen(true);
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
    if inkWidgetRef.IsValid(this.m_gogButtonWidgetRef) {
      inkWidgetRef.RegisterToCallback(this.m_gogButtonWidgetRef, n"OnHoverOver", this, n"OnCTGogHover");
    }
  }
  return result;
}

// Set from the row's own metadata, into the place name's own text (m_type, loadGameMenu.script line 1018: the game sets it
// from metadata.locationName, a display string, each time the row is filled). Load test 2: a widget added beside it drew
// over it, since its parent is no flow, so "Completion 6.4%" is appended to that text instead. Called when the row is filled,
// and again when a figure arrives later (a hover that finds a sidecar, or the plugin's scan finishing).
// Load test 3 showed no text at all: D44 logs what this writes and, on the next call, what m_type reads (does the game
// overwrite it?), and dumps the ink layout around m_type once so the next placement rests on its real sizes.
@addMethod(LoadListItem)
public func CTUpdateRow() {
  let store = SidecarStore.Get();
  if !IsDefined(store) || !IsDefined(this.m_metadata) {
    return;
  }
  let place = inkWidgetRef.Get(this.m_type) as inkText;
  if !IsDefined(place) {
    store.Diag("row: m_type is not a text widget");
    return;
  }
  let shown = inkWidgetRef.IsVisible(this.m_type);
  // The place text is read back from the widget, not taken from metadata.locationName: that is a localization key
  // ("LocKey#10959", load test 4) the widget localizes when it shows it, so a key with text appended would show raw. What the
  // widget reads is the localized name the game set; when it reads our own last line, the game's text is the one we kept.
  let reads = place.GetText();
  let base = reads;
  if NotEquals(this.m_ctWrote, "") && Equals(reads, this.m_ctWrote) {
    base = this.m_ctBase;
  }
  store.DiagRow();
  let found = store.Lookup(this.m_metadata);
  let has = IsDefined(found) && IsDefined(found.figures);
  let text = CompletionFormat.RowValueText(has, has ? found.figures.overall.pct10 : -1);
  if !store.ShowOnLoadScreen() {
    text = "";
  }
  let line = CompletionFormat.PlaceWithCompletion(base, text);
  store.Diag("row " + this.m_metadata.internalName + ": visible " + ToString(shown) + ", figures " + ToString(has) +
    ", value '" + text + "', m_type reads '" + reads + "', last written '" + this.m_ctWrote + "', writing '" + line + "'");
  store.CTDumpOnce(this);
  if !shown || Equals(line, reads) {
    return;  // no place name shown (the game hides it), or nothing to change: the game's own text stays as it set it
  }
  place.SetFitToContent(true);
  place.SetText(line);
  this.m_ctBase = base;
  this.m_ctWrote = Equals(text, "") ? "" : line;
}

// The ink layout around the place name: the widget itself and everything in its parent, with sizes, margins and names.
@addMethod(LoadListItem)
public func CTDumpStructure() {
  let store = SidecarStore.Get();
  let place = inkWidgetRef.Get(this.m_type);
  let size = place.GetDesiredSize();
  store.Diag("dump m_type: name " + NameToString(place.GetName()) + ", class " + NameToString(place.GetClassName()) + ", width " +
    FloatToString(size.X) + ", height " + FloatToString(size.Y) + ", fit " + ToString((place as inkText).GetFitToContent()));
  let parent = place.GetParentWidget() as inkCompoundWidget;
  let level = 0;
  while IsDefined(parent) && level < 3 {
    store.Diag("dump parent " + IntToString(level) + ": name " + NameToString(parent.GetName()) + ", class " +
      NameToString(parent.GetClassName()) + ", children " + IntToString(parent.GetNumChildren()));
    let i = 0;
    while i < parent.GetNumChildren() && i < 12 {
      let child = parent.GetWidgetByIndex(i);
      let csize = child.GetDesiredSize();
      let margin = child.GetMargin();
      store.Diag("dump   child " + IntToString(i) + ": " + NameToString(child.GetName()) + " (" + NameToString(child.GetClassName()) +
        "), visible " + ToString(child.IsVisible()) + ", " + FloatToString(csize.X) + " x " + FloatToString(csize.Y) +
        ", margin " + FloatToString(margin.left) + "," + FloatToString(margin.top));
      i += 1;
    }
    parent = parent.GetParentWidget() as inkCompoundWidget;
    level += 1;
  }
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
  fade.SetEndTransparency(0.75);
  fade.SetDuration(0.1);
  def.AddInterpolator(fade);
  let proxy = panel.PlayAnimation(def);
  if !IsDefined(proxy) {
    return false;
  }
  proxy.RegisterToCallback(inkanimEventType.OnFinish, this, n"OnCTPoll");
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.DiagChain(1);
  }
  return true;
}

@addMethod(LoadGameMenuGameController)
protected cb func OnCTPoll(proxy: ref<inkAnimProxy>) -> Bool {
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.DiagChain(-1);
  }
  if IsDefined(store) && !store.IsCurrentMenu(this) {
    return true;  // a closed menu's fade: its chain ends here, the open menu's chain is the store's only one
  }
  if IsDefined(store) && store.PollTick() {
    if !this.CTStartPoll() {
      store.StopPolling();
    }
  } else if IsDefined(this.m_ctPanel) {
    this.m_ctPanel.Root().SetOpacity(1.0);
  }
  return true;
}

// The screen closing, for the load-test diagnostics only (SidecarStore.DiagScreen): it counts opens and closes.
@wrapMethod(LoadGameMenuGameController)
protected cb func OnUninitialize() -> Bool {
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.DiagScreen(false);
  }
  return wrappedMethod();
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
  if Equals(newState, inkEButtonState.Hover) {
    let store = SidecarStore.Get();
    if IsDefined(store) {
      if IsDefined(item) {
        store.ShowFor(item.CTMetadata(), item);
      } else {
        // A lifepath group header (LoadListGroup) is no save: the panel empties as at open, not keeping the last save's figures.
        store.ShowFor(null, null);
      }
    }
  }
  return result;
}

// The Cross Progression button is no list row at all: hovering it empties the panel the same way.
@addMethod(LoadGameMenuGameController)
protected cb func OnCTGogHover(evt: ref<inkPointerEvent>) -> Bool {
  let store = SidecarStore.Get();
  if IsDefined(store) {
    store.ShowFor(null, null);
  }
  return false;
}
