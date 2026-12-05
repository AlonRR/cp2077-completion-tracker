module CompletionTracker

// D4: one text line at the top of the journal screen. The text comes from CompletionSystem; the screen only hosts the widget.

@addField(questLogGameController)
private let m_ctHeader: wref<inkText>;

@wrapMethod(questLogGameController)
protected cb func OnInitialize() -> Bool {
  let result = wrappedMethod();
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if IsDefined(system) {
    let header = new inkText();
    header.SetName(n"ctHeader");
    header.SetFontFamily("base\\gameplay\\gui\\fonts\\raj\\raj.inkfontfamily");
    header.SetFontStyle(n"Medium");
    header.SetFontSize(34);
    header.SetTintColor(new HDRColor(1.1761, 0.8809, 0.2, 1.0));
    header.SetAnchor(inkEAnchor.TopLeft);
    header.SetMargin(new inkMargin(80.0, 20.0, 0.0, 0.0));
    header.SetVisible(system.ShowInJournal() && system.HasCommitted());
    header.Reparent(this.GetRootCompoundWidget());
    this.m_ctHeader = header;
    system.AttachHeader(header);
    // the screen was opened: ask Lua for a fresh count (it polls TakeRefreshRequest)
    system.RequestRefresh();
  }
  return result;
}

@wrapMethod(questLogGameController)
protected cb func OnJournalReady(entryHash: Uint32, className: CName, notifyOption: JournalNotifyOption, changeType: JournalChangeType) -> Bool {
  let result = wrappedMethod(entryHash, className, notifyOption, changeType);
  let system = CompletionSystem.Get((this.GetPlayerControlledObject() as GameObject).GetGame());
  if IsDefined(system) {
    system.UpdateHeader();
  }
  return result;
}
