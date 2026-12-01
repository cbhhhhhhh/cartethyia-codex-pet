import AppKit

let app=NSApplication.shared
app.setActivationPolicy(.regular)
let previous=NSWorkspace.shared.frontmostApplication
let pet=Int32(CommandLine.arguments[1])!
let output=URL(fileURLWithPath:CommandLine.arguments[2])
let win=NSWindow(contentRect:NSRect(x:80,y:100,width:450,height:275),styleMask:[.titled,.closable,.resizable],backing:.buffered,defer:false)
win.title="卡提希娅 · 全屏切换测试"
win.collectionBehavior=[.fullScreenPrimary]
let label=NSTextField(labelWithString:"这个窗口将自动进入并退出全屏，以验证桌宠隐藏与恢复。")
label.frame=NSRect(x:18,y:80,width:410,height:70)
label.maximumNumberOfLines=3; win.contentView?.addSubview(label)
let small=NSPanel(contentRect:NSRect(x:40,y:60,width:115,height:90),styleMask:.borderless,backing:.buffered,defer:false)
small.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary]; small.level = .floating
var frames=[[String:Any]]()
func inspect(_ tag:String) {
  let info=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],0) as? [[String:Any]] ?? []
  let petCount=info.filter { $0[kCGWindowOwnerPID as String] as? Int32 == pet && $0[kCGWindowLayer as String] as? Int == NSWindow.Level.floating.rawValue }.count
  let session=CGSessionCopyCurrentDictionary() as? [String:Any]
  frames.append(["phase":tag,"petWindows":petCount,"fullScreenStyle":win.styleMask.contains(.fullScreen),
                 "frontmost":NSWorkspace.shared.frontmostApplication?.processIdentifier == ProcessInfo.processInfo.processIdentifier,
                 "sessionLocked":session?["CGSSessionScreenIsLocked"] as? Bool ?? false])
}
win.center(); app.activate(ignoringOtherApps:true); win.makeKeyAndOrderFront(nil)
DispatchQueue.main.asyncAfter(deadline:.now()+1.3) { inspect("window"); win.toggleFullScreen(nil) }
DispatchQueue.main.asyncAfter(deadline:.now()+3.2) { small.orderFrontRegardless() }
DispatchQueue.main.asyncAfter(deadline:.now()+5.2) { inspect("fullscreen-with-floating-panel"); small.orderOut(nil); win.toggleFullScreen(nil) }
DispatchQueue.main.asyncAfter(deadline:.now()+8.2) {
  inspect("restored")
  try! JSONSerialization.data(withJSONObject:frames,options:[.prettyPrinted,.sortedKeys]).write(to:output)
  win.orderOut(nil); previous?.activate(options:[]); app.terminate(nil)
}
app.run()
