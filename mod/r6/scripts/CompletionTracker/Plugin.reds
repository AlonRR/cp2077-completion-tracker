module CompletionTracker

// The optional RED4ext plugin (D9 (b), native/plugin/Main.cpp): it reads the save a load-screen row points to and returns
// the sidecar JSON tracker/scan.py would write. Reached by name through Codeware's Reflection, never by a `native func`
// declaration, so the mod loads and works the same without the DLL (a row with no sidecar then shows a dash).
public abstract class CTPlugin {

  public static func Available() -> Bool {
    let f = Reflection.GetGlobalFunction(n"CompletionTracker_PluginVersion");
    if !IsDefined(f) {
      return false;
    }
    let ok = false;
    let v = f.Call([], ok);
    if !ok {
      return false;
    }
    return FromVariant<Int32>(v) >= 1;
  }

  // The count settings the plugin reads for each scan, as one text; "" without the plugin.
  public static func Switches() -> String {
    let f = Reflection.GetGlobalFunction(n"CompletionTracker_CountSwitches");
    if !IsDefined(f) {
      return "";
    }
    let ok = false;
    let v = f.Call([], ok);
    if !ok {
      return "";
    }
    return FromVariant<String>(v);
  }

  // A ticket for a scan of the row's save, or 0 when the plugin is absent or refused.
  public static func Request(metadata: ref<SaveMetadataInfo>) -> Int32 {
    let f = Reflection.GetGlobalFunction(n"CompletionTracker_RequestScan");
    if !IsDefined(f) || !IsDefined(metadata) {
      return 0;
    }
    let args: array<Variant>;
    ArrayPush(args, ToVariant(metadata.internalName));
    ArrayPush(args, ToVariant(metadata.playthroughID));
    ArrayPush(args, ToVariant(Cast<Int64>(metadata.playTime)));
    // Phantom Liberty counts when this game has it, as the live journal counts it, even on a save made before it
    // (load test 7, 6 Dec 2026: a 2.31 save read 80 of 290 on the panel and 80 of 343 in the journal).
    ArrayPush(args, ToVariant(IsEP1()));
    let ok = false;
    let v = f.Call(args, ok);
    if !ok {
      return 0;
    }
    return FromVariant<Int32>(v);
  }

  // Load-test diagnostics (SidecarStore.DiagTick): the plugin appends one line to its own log. A release plugin does nothing.
  public static func DiagNote(kind: String, openCount: Int32) {
    let f = Reflection.GetGlobalFunction(n"CompletionTracker_DiagNote");
    if !IsDefined(f) {
      return;
    }
    let args: array<Variant>;
    ArrayPush(args, ToVariant(kind));
    ArrayPush(args, ToVariant(openCount));
    let ok = false;
    f.Call(args, ok);
    if !ok {
      return;
    }
  }

  // "" while the scan runs; then the sidecar JSON, once.
  public static func Take(ticket: Int32) -> String {
    let f = Reflection.GetGlobalFunction(n"CompletionTracker_TakeResult");
    if !IsDefined(f) || ticket == 0 {
      return "";
    }
    let args: array<Variant>;
    ArrayPush(args, ToVariant(ticket));
    let ok = false;
    let v = f.Call(args, ok);
    if !ok {
      return "";
    }
    return FromVariant<String>(v);
  }
}
