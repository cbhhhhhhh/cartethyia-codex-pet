import AppKit
import AVFoundation
import QuartzCore
import ScreenCaptureKit

let roles=["cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika"]
let roleLabels=["卡提希娅","莉莉","弗洛洛","菲比","达妮娅","守岸人","西格莉卡"]
let demo=[["拉一段小提琴","写下旅途一笔"],["轻闻指间的百合","给花枝换上清水"],
 ["用棒尖标出四拍节奏","提弓拉过一段短旋律"],["双手摇响一枚金铃","一手按键一手拉开琴箱"],
 ["绕着小挂偶回身","将纸飞机举高掷出"],["让蓝蝶从指尖起飞","轻拨小竖琴的一根弦"],["给双辫各系一只紫蝴蝶","伸长手臂够高处的路标"]]
let args=Array(CommandLine.arguments.dropFirst())
guard args.count>=2 else{fatalError("audit|still|single|seven OUTPUT")}
let mode=args[0],output=URL(fileURLWithPath:args[1])
let app=NSApplication.shared
app.setActivationPolicy(.accessory)
func require(_ ok:Bool,_ name:String){if !ok{FileHandle.standardError.write(Data(("Failed: "+name+"\n").utf8));exit(1)}}
func sprite(_ index:Int)->Sprite {
 let s=Sprite(frame:NSRect(x:0,y:0,width:288,height:312))
 require(s.load(roles[index]),"load "+roles[index]);require(s.motionBook?.plan != nil,"native joint path "+roles[index])
 return s
}
if mode=="surface-parity" {
 Task { @MainActor in
   do {try await captureSurfaceParity(output,roles:roles,cues:demo,makeSprite:sprite);NSApp.terminate(nil)}
   catch {FileHandle.standardError.write(Data(String(describing:error).utf8));exit(1)}
 }
 app.run();exit(0)
}
if mode=="pose" {
 guard args.count==5,let index=roles.firstIndex(of:args[2]),let fraction=Double(args[4]) else{fatalError("pose OUTPUT ROLE ACTION FRACTION")}
 let s=sprite(index),book=s.motionBook!,t=ProcessInfo.processInfo.systemUptime
 _=book.cue("@idle",loop:true,at:t-2)
 guard let plan=book.cue(args[3],loop:false,at:t) else{fatalError(args[3])}
 let img=NSImage(size:NSSize(width:432,height:468))
 img.lockFocus()
 NSColor(srgbRed:0.95,green:0.93,blue:0.89,alpha:1).setFill();NSBezierPath(rect:CGRect(origin:.zero,size:img.size)).fill()
 plan.draw(in:NSGraphicsContext.current!.cgContext,rect:CGRect(origin:.zero,size:img.size),at:t+fraction*plan.first.seconds)
 img.unlockFocus()
 try NSBitmapImageRep(data:img.tiffRepresentation!)!.representation(using:.png,properties:[:])!.write(to:output)
 exit(0)
}
if mode=="export-single" || mode=="export-seven" {
 let solo=mode=="export-single",indices=solo ? [0]:Array(roles.indices)
 try exportPerformance(output,single:solo,actors:indices.map(sprite),titles:indices.map{roleLabels[$0]},cues:indices.map{demo[$0]})
 exit(0)
}
if mode=="audit" {
 var results=[[String:Any]]()
 for i in roles.indices {
  let s=sprite(i),book=s.motionBook!,titles=s.clipLibrary!.clips.keys.sorted()
  var maxBuild=0.0,draws=0
  for key in titles {
   autoreleasepool{
    let before=ProcessInfo.processInfo.systemUptime
    require(s.playClip(key),"unplayable "+key)
    guard let m=book.plan else{fatalError("Missing native plan")}
    require(m.key==key && s.activeClip?.key==key,"lookup "+key)
    maxBuild=max(maxBuild,ProcessInfo.processInfo.systemUptime-before)
    require(m.first.count>=80,"dense motion "+key)
    let (sec,t)=m.section(at:m.start+m.first.seconds * 0.51)
    let i=sec.keys.firstIndex(of:"head")!,f=sec.sample(i,t)
    require(f.reveal==1 && f.width>30 && f.height>40,"rigid visible head "+key)
    let image=NSImage(size:NSSize(width:128,height:139))
    image.lockFocus();m.draw(in:NSGraphicsContext.current!.cgContext,rect:CGRect(x:0,y:0,width:128,height:139),at:m.start+m.first.seconds * 0.51);image.unlockFocus()
    let center=CGPoint(x:f.x,y:f.y-f.height * 0.32)
    require(m.contains(center,at:m.start+m.first.seconds * 0.51),"head alpha hit "+key)
    draws+=1
   }
  }
  s.pose("idle");require(s.activeClip==nil && book.plan?.key=="@idle","finish")
  results.append(["id":roles[i],"actions":draws,"maximumRequestMs":maxBuild*1000])
 }
 try JSONSerialization.data(withJSONObject:results,options:[.prettyPrinted,.sortedKeys]).write(to:output)
 exit(0)
}
if mode=="sheets" {
 try FileManager.default.createDirectory(at:output,withIntermediateDirectories:true)
 let instants=[0.0,0.21,0.38,0.57,0.76,0.91,1.0]
 for i in roles.indices {
  let s=sprite(i),book=s.motionBook!,titles=s.clipLibrary!.clips.keys.sorted()
  for start in stride(from:0,to:titles.count,by:8){
   try autoreleasepool{
    let count=min(8,titles.count-start),width=880,height=47+count*128
    let page=NSImage(size:NSSize(width:width,height:height));page.lockFocus()
    let ink=NSColor(calibratedWhite:0.14,alpha:1),paper=NSColor(calibratedWhite:0.97,alpha:1)
    paper.setFill();NSBezierPath(rect:CGRect(x:0,y:0,width:width,height:height)).fill()
    let header=roleLabels[i]+"  ·  "+String(start+1)+"–"+String(start+count)+" / "+String(titles.count)
    (header as NSString).draw(at:CGPoint(x:12,y:height-28),withAttributes:[.font:NSFont.systemFont(ofSize:16,weight:.semibold),.foregroundColor:ink])
    for (col,u) in instants.enumerated(){
      (String(Int((u*100).rounded()))+"%" as NSString).draw(at:CGPoint(x:184+col*101,y:height-43),withAttributes:[.font:NSFont.monospacedDigitSystemFont(ofSize:11,weight:.regular),.foregroundColor:ink])
    }
    for row in 0..<count {
     let key=titles[start+row],t=ProcessInfo.processInfo.systemUptime
     book.cue("@idle",loop:true,at:t-3)
     guard let plan=book.cue(key,loop:false,at:t) else{fatalError(key)}
     let y=height-47-(row+1)*128
     let dark=row%2==1
     (dark ? NSColor(calibratedRed:0.22,green:0.235,blue:0.27,alpha:1):paper).setFill()
     NSBezierPath(rect:CGRect(x:0,y:y,width:width,height:128)).fill()
     (key as NSString).draw(in:CGRect(x:11,y:y+42,width:135,height:50),withAttributes:[.font:NSFont.systemFont(ofSize:13,weight:.medium),.foregroundColor:dark ? NSColor.white:ink])
     (String(format:"%.2f s",plan.first.seconds) as NSString).draw(at:CGPoint(x:11,y:y+28),withAttributes:[.font:NSFont.monospacedDigitSystemFont(ofSize:11,weight:.regular),.foregroundColor:dark ? NSColor.lightGray:NSColor.darkGray])
     for (col,u) in instants.enumerated(){
       plan.draw(in:NSGraphicsContext.current!.cgContext,rect:CGRect(x:147+col*102,y:y+4,width:105,height:115),at:t+u*plan.first.seconds)
     }
    }
    page.unlockFocus()
    let name=String(format:"%@-%03d.jpg",roles[i],start+1)
    try NSBitmapImageRep(data:page.tiffRepresentation!)!.representation(using:.jpeg,properties:[.compressionFactor:0.85])!.write(to:output.appendingPathComponent(name))
   }
  }
 }
 exit(0)
}
if mode=="still" {
 let width=1120,height=660,img=NSImage(size:NSSize(width:width,height:height))
 img.lockFocus();NSColor(calibratedRed:0.97,green:0.95,blue:0.92,alpha:1).setFill();NSBezierPath(rect:CGRect(x:0,y:0,width:width,height:height)).fill()
 for i in roles.indices{let s=sprite(i);require(s.playClip(demo[i][0]),"pose")
   let m=s.motionBook!.plan!,rect=CGRect(x:(i%4)*278,y:i<4 ? 330:0,width:264,height:286)
   m.draw(in:NSGraphicsContext.current!.cgContext,rect:rect,at:m.start+m.first.seconds * 0.5)
   (roleLabels[i] as NSString).draw(at:CGPoint(x:rect.minX+96,y:rect.maxY+6),withAttributes:[.font:NSFont.systemFont(ofSize:17,weight:.semibold),.foregroundColor:NSColor.darkGray])
 }
 img.unlockFocus()
 try NSBitmapImageRep(data:img.tiffRepresentation!)!.representation(using:.png,properties:[:])!.write(to:output);exit(0)
}
final class Recorder:NSObject,SCRecordingOutputDelegate {
 var stream:SCStream?,output:SCRecordingOutput?;var onStart:(()->Void)?
 func start(_ win:NSWindow,_ file:URL,_ w:Int,_ h:Int) async throws{
  let list=try await SCShareableContent.currentProcess
  guard let own=list.windows.first(where:{$0.windowID==UInt32(win.windowNumber)}) else {throw NSError(domain:"Window not visible",code:1)}
  let cfg=SCStreamConfiguration();cfg.width=w;cfg.height=h;cfg.showsCursor=false;cfg.capturesAudio=false;cfg.captureMicrophone=false
  cfg.ignoreShadowsSingleWindow=true;cfg.includeChildWindows=false;cfg.queueDepth=5;cfg.minimumFrameInterval=CMTime(value:1,timescale:60)
  let filter=SCContentFilter(desktopIndependentWindow:own),stream=SCStream(filter:filter,configuration:cfg,delegate:nil)
  let spec=SCRecordingOutputConfiguration();spec.outputURL=file;spec.videoCodecType = .h264;spec.outputFileType = .mp4
  let out=SCRecordingOutput(configuration:spec,delegate:self);self.stream=stream;output=out;try stream.addRecordingOutput(out);try await stream.startCapture()
 }
 func recordingOutputDidStartRecording(_ recordingOutput:SCRecordingOutput){DispatchQueue.main.async{self.onStart?()}}
 func recordingOutputDidFinishRecording(_ recordingOutput:SCRecordingOutput){DispatchQueue.main.async{NSApp.terminate(nil)}}
 func recordingOutput(_ recordingOutput:SCRecordingOutput,didFailWithError error:Error){fatalError(error.localizedDescription)}
}
let limbs=mode=="limbs",single=mode=="single" || limbs,W=single ? 680:1120,H=single ? 650:800
let win=NSWindow(contentRect:NSRect(x:0,y:0,width:W,height:H),styleMask:.borderless,backing:.buffered,defer:false)
let board=NSView(frame:win.frame);board.wantsLayer=true;board.layer?.backgroundColor=NSColor(srgbRed:0.97,green:0.955,blue:0.925,alpha:1).cgColor
win.contentView=board;win.isOpaque=true;win.isReleasedWhenClosed=false;win.hasShadow=false;win.level = .floating;win.ignoresMouseEvents=true
win.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary,.transient]
var actors=[Sprite](),labels=[NSTextField]()
func label(_ text:String,_ x:Int,_ y:Int,_ w:Int,_ size:Int)->NSTextField{
 let l=NSTextField(labelWithString:text);l.alignment = .center;l.textColor=NSColor(srgbRed:0.24,green:0.21,blue:0.19,alpha:1)
 l.font=NSFont.systemFont(ofSize:Double(size),weight:.medium);l.frame=CGRect(x:x,y:y,width:w,height:size+15);board.addSubview(l);return l
}
for i in (single ? [0]:Array(roles.indices)){
 let s=sprite(i),w=single ? 453:239,h=single ? 491:259;
 let x=single ? (W-w)/2:(i%4)*274+(i<4 ? 26:161),y=single ? 55:(i<4 ? 465:80)
 s.frame=CGRect(x:x,y:y,width:w,height:h);board.addSubview(s);actors.append(s)
 _=label(roleLabels[i],x,y+h+5,w,single ? 25:18);labels.append(label("空手待机",x-13,y-36,w+26,single ? 19:15))
}
win.center();win.orderFrontRegardless();win.displayIfNeeded()
for s in actors{s.refreshClipLayer(visible:true)}
let rec=Recorder()
func schedule(_ after:Double,_ f:@escaping ()->Void){DispatchQueue.main.asyncAfter(deadline:.now()+after,execute:f)}
rec.onStart={
 if limbs{
  let cues:[(Double,String)]=[(0.65,"踢起一支羽毽"),(5.05,"蹲下系好鞋带"),(9.95,"睡眼惺忪地醒来")]
  for (time,key) in cues{schedule(time){require(actors[0].playClip(key),key);labels[0].stringValue=key}}
  schedule(14.6){actors[0].pose("idle");labels[0].stringValue="空手待机"}
  schedule(15.85){Task{try await rec.stream?.stopCapture()}}
  return
 }
 schedule(0.65){for i in actors.indices {require(actors[i].playClip(demo[i][0]),"first cue");labels[i].stringValue=demo[i][0]}}
 if single{
  schedule(7.78){actors[0].pose("idle");labels[0].stringValue="收弓 · 空手待机"}
  schedule(8.78){require(actors[0].playClip(demo[0][0]),"repeat");labels[0].stringValue=demo[0][0]}
 }
 schedule(single ? 12.11:2.70){for i in actors.indices {require(actors[i].playClip(demo[i][1]),"interrupt");labels[i].stringValue=demo[i][1]}}
 let finish=single ? 16.8:6.45
 schedule(finish){for i in actors.indices {actors[i].pose("idle");labels[i].stringValue="空手待机"}}
 schedule(finish+1.25){Task{try await rec.stream?.stopCapture()}}
}
schedule(0.4){Task {do{try await rec.start(win,output,W,H)}catch{fatalError(String(describing:error))}}}
schedule(35){fatalError("Window recording deadline")}
app.run()
