import AppKit
import ScreenCaptureKit
import QuartzCore

// Capture only the test window. Compare the actual compositor against the export at
// the same pose, including a live discrete keyframe that has advanced through the atlas.
@MainActor
func captureSurfaceParity(_ directory:URL, roles:[String], cues:[[String]], makeSprite:(Int)->Sprite) async throws {
  let w=144,h=156,columns=5
  let box=CGRect(x:0,y:0,width:w*columns,height:h*3)
  let window=NSWindow(contentRect:box,styleMask:.borderless,backing:.buffered,defer:false)
  let board=NSView(frame:box);board.wantsLayer=true
  let background=NSColor(srgbRed:0.90,green:0.89,blue:0.85,alpha:1).cgColor
  window.contentView=board;window.backgroundColor=NSColor(cgColor:background)
  window.isReleasedWhenClosed=false;window.hasShadow=false;window.isOpaque=true
  window.ignoresMouseEvents=true;window.level = .floating
  window.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary,.transient]
  window.center();window.orderFrontRegardless()
  defer{window.orderOut(nil)}
  try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:true)
  let list=try await SCShareableContent.currentProcess
  guard let own=list.windows.first(where:{$0.windowID==UInt32(window.windowNumber)}) else{
    throw NSError(domain:"WindowServer did not list the parity window",code:1)
  }
  let filter=SCContentFilter(desktopIndependentWindow:own)
  let config=SCStreamConfiguration();config.width=w*columns*2;config.height=h*3*2
  config.ignoreShadowsSingleWindow=true;config.showsCursor=false;config.includeChildWindows=false
  for (index,id) in roles.enumerated() {
    let actor=makeSprite(index),book=actor.motionBook!
    let poses=[("@idle",0.34,false),(cues[index][0],0.52,false),(cues[index][0],0.52,true),
               (cues[index][1],0.31,true),(cues[index][1],0.74,false)]
    var surfaces=[MotionSurface](),plans=[MotionPlan]()
    CATransaction.begin();CATransaction.setDisableActions(true)
    let root=board.layer!;root.sublayers=nil;root.backgroundColor=background
    for (col,item) in poses.enumerated() {
      // Saturated green separates cream gloves and pale skin from the test ground.
      let paper=item.2 ? NSColor(srgbRed:0.12,green:0.72,blue:0.22,alpha:1).cgColor:background
      let now=ProcessInfo.processInfo.systemUptime
      book.reset();_ = book.cue("@idle",loop:true,at:now-2)
      let source=book.cue(item.0,loop:false,at:now)!.first
      let selected=source.keys.indices.filter{ !item.2 || ["arm0","arm1"].contains(source.keys[$0]) }
      let active=selected.map{source.sample($0,source.seconds*item.1)}
      let values:[Float]=active.flatMap{v in [v.x,v.y,v.angle,v.width,v.height,v.reveal,Double(v.cell)].map(Float.init)}
      var earlier=values
      for (j,i) in selected.enumerated() where ["arm0","arm1"].contains(source.keys[i]) {
        earlier[j*7+6]=Float((Int(values[j*7+6])+61)%197)
      }
      let section=MotionSection(keys:selected.map{source.keys[$0]},textures:selected.map{source.textures[$0]},
                                values:earlier+values+values,count:3,seconds:8)
      let frame=CGRect(x:0,y:0,width:w,height:h)
      func tile(_ row:Int)->CALayer{
        let layer=CALayer();layer.frame=CGRect(x:col*w,y:row*h,width:w,height:h)
        layer.backgroundColor=paper;layer.contentsScale=2;root.addSublayer(layer);return layer
      }
      for (row,age) in [(2,9.0),(1,5.5)] {
        let plan=MotionPlan(book,section,nil,now-age,item.0,false),surface=MotionSurface()
        surface.show(plan,in:tile(row),size:frame.size);surfaces.append(surface);plans.append(plan)
      }
      let ctx=CGContext(data:nil,width:w*2,height:h*2,bitsPerComponent:8,bytesPerRow:w*8,
                        space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
      ctx.scaleBy(x:2,y:2);ctx.setFillColor(paper);ctx.fill(frame)
      plans.last!.draw(in:ctx,rect:frame,at:now)
      tile(0).contents=ctx.makeImage()!
      if item.2 {
        var mask=Data("P5\n\(w) \(h)\n255\n".utf8)
        let displayed=plans.last!
        for y in 0..<h {for x in 0..<w {
          let point=CGPoint(x:(Double(x)+0.5)*2,y:(Double(y)+0.5)*2)
          mask.append(displayed.contains(point,at:now) ? 255:0)
        }}
        try mask.write(to:directory.appendingPathComponent(id+"-"+String(col)+".pgm"))
      }
    }
    CATransaction.commit();CATransaction.flush();window.displayIfNeeded()
    try await Task.sleep(nanoseconds:250_000_000)
    let shot=try await SCScreenshotManager.captureImage(contentFilter:filter,configuration:config)
    let rep=NSBitmapImageRep(cgImage:shot)
    try rep.representation(using:.png,properties:[:])!.write(to:directory.appendingPathComponent(id+".png"))
    withExtendedLifetime((surfaces,plans,actor)){}
  }
}
