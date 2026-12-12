import AppKit
import AVKit

/// A resizable native viewer for the original alpha track. Closing releases
/// the decoder. The normal desktop and role-library players keep their own clocks.
final class FilmPreview: NSObject, NSWindowDelegate {
  private var window:NSWindow?
  private let view=AVPlayerView()
  private var saveButton:NSButton?
  private var source:URL?
  func open(_ file:URL,title:String,sample:Bool=false) {
    if window==nil {
      let w=NSWindow(contentRect:NSRect(x:0,y:0,width:720,height:752),
                     styleMask:[.titled,.closable,.resizable,.miniaturizable],
                     backing:.buffered,defer:false)
      w.isReleasedWhenClosed=false;w.delegate=self;w.center()
      view.controlsStyle = .floating
      view.showsFullScreenToggleButton=true
      view.videoGravity = .resizeAspect
      view.frame=NSRect(x:0,y:32,width:720,height:720)
      view.autoresizingMask=[.width,.height]
      w.contentView?.addSubview(view)
      let save=NSButton(title:"导出透明原片…",target:self,action:#selector(saveMovie))
      saveButton=save
      save.frame.origin=CGPoint(x:12,y:4);save.sizeToFit()
      w.contentView?.addSubview(save)
      window=w
    }
    source=sample ? nil:file;saveButton?.isHidden=sample
    window?.title=title+(sample ? " · 动作实录":" · 2048 × 2048 · 24 fps")
    view.player=AVPlayer(url:file)
    window?.makeKeyAndOrderFront(nil)
    view.player?.play()
  }
  @objc private func saveMovie() {
    guard let file=source,let window else{return}
    let panel=NSSavePanel()
    panel.nameFieldStringValue=file.lastPathComponent
    panel.allowedContentTypes=[.quickTimeMovie]
    panel.beginSheetModal(for:window) {response in
      guard response == .OK,let destination=panel.url else{return}
      do {try Data(contentsOf:file,options:.mappedIfSafe).write(to:destination,options:.atomic)}
      catch {NSAlert(error:error).runModal()}
    }
  }
  func windowWillClose(_ notification:Notification) {
    view.player?.pause();view.player=nil;source=nil
  }
}
