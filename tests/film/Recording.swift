import AppKit
import ScreenCaptureKit
import AVFoundation

final class Recorder:NSObject,SCRecordingOutputDelegate {
 var stream:SCStream?,output:SCRecordingOutput?;var onStart:(()->Void)?
 private var finishSamples=false
 @MainActor func stop() async throws {
  if let stream {try await stream.stopCapture()}
  else {finishSamples=true}
 }

 // A stream can stop delivering changed frames when the desktop is inactive.
 // Sample this test window directly in that case. Keep the actual capture
 // timestamps, including delays. The player runs on its normal clock.
 @MainActor private func sample(_ filter:SCContentFilter, _ cfg:SCStreamConfiguration, _ file:URL) async throws {
  cfg.pixelFormat=kCVPixelFormatType_32BGRA
  let writer=try AVAssetWriter(outputURL:file,fileType:.mp4)
  let input=AVAssetWriterInput(mediaType:.video,outputSettings:[
   AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:cfg.width,AVVideoHeightKey:cfg.height,
   AVVideoCompressionPropertiesKey:[AVVideoAverageBitRateKey:5000000]])
  let receiver=writer.inputPixelBufferReceiver(for:input,pixelBufferAttributes:nil)
  try writer.start()
  writer.startSession(atSourceTime:.zero)
  let clock=ProcessInfo.processInfo
  let start=clock.systemUptime
  onStart?()
  while !finishSamples {
   let before=clock.systemUptime
   let sample=try await SCScreenshotManager.captureSampleBuffer(contentFilter:filter,configuration:cfg)
   let time=CMTime(seconds:clock.systemUptime-start,preferredTimescale:60000)
   if let image=CMSampleBufferGetImageBuffer(sample) {
    _ = try receiver.appendImmediately(CVReadOnlyPixelBuffer(unsafeBuffer:image),with:time)
   }
   let gap=1.0/45.0-(clock.systemUptime-before)
   if gap>0 {try await Task.sleep(nanoseconds:UInt64(gap*1e9))}
  }
  receiver.finish()
  await writer.finishWriting()
  guard writer.status == .completed else {throw writer.error ?? NSError(domain:"Recording failed",code:1)}
  NSApp.terminate(nil)
 }

 @MainActor func start(_ win:NSWindow,_ file:URL,_ w:Int,_ h:Int) async throws{
  let list=try await SCShareableContent.currentProcess
  guard let own=list.windows.first(where:{$0.windowID==UInt32(win.windowNumber)}) else {throw NSError(domain:"Window not visible",code:1)}
  let cfg=SCStreamConfiguration();cfg.width=w;cfg.height=h;cfg.showsCursor=false;cfg.capturesAudio=false;cfg.captureMicrophone=false
  cfg.ignoreShadowsSingleWindow=true;cfg.includeChildWindows=false;cfg.queueDepth=5;cfg.minimumFrameInterval=CMTime(value:1,timescale:60)
  let filter=SCContentFilter(desktopIndependentWindow:own)
  if ProcessInfo.processInfo.environment["PET_PLUS_SAMPLE_WINDOW"]=="1" {
   try await sample(filter,cfg,file)
   return
  }
  let stream=SCStream(filter:filter,configuration:cfg,delegate:nil)
  let spec=SCRecordingOutputConfiguration();spec.outputURL=file;spec.videoCodecType = .h264;spec.outputFileType = .mp4
  let out=SCRecordingOutput(configuration:spec,delegate:self);self.stream=stream;output=out;try stream.addRecordingOutput(out);try await stream.startCapture()
 }
 func recordingOutputDidStartRecording(_ recordingOutput:SCRecordingOutput){DispatchQueue.main.async{self.onStart?()}}
 func recordingOutputDidFinishRecording(_ recordingOutput:SCRecordingOutput){DispatchQueue.main.async{NSApp.terminate(nil)}}
 func recordingOutput(_ recordingOutput:SCRecordingOutput,didFailWithError error:Error){fatalError(error.localizedDescription)}
}

// Record only this test window. Use the production Host, no scripted frame rendering.
enum RecordingScene { case request, work, sleep, gaze }

func recordHandoff(_ destination:URL, scene:RecordingScene = .request) {
  let app=NSApplication.shared
  app.setActivationPolicy(.accessory)
  let h=Host(), recorder=Recorder()
  h.s.config.select(roleID)
  h.s.config.randomActions=false;h.s.config.muted=true;h.s.config.notifications=false
  h.s.config.fullResolution=true
  let win=h.overlay
  win.contentView=h.sprite;h.sprite.host=h
  win.setFrame(CGRect(x:30,y:42,width:312,height:312),display:true)
  win.level = .floating;win.isOpaque=true;win.hasShadow=false;win.ignoresMouseEvents=true
  win.backgroundColor=NSColor(srgbRed:0.965,green:0.95,blue:0.93,alpha:1)
  win.orderFrontRegardless()
  require(h.sprite.load(roleID),"recording load")
  let player=h.sprite.film!
  player.setVisible(true)
  let next=followup
  func work(_ status:String) {
    h.s.status=status
    h.acceptPresentation(status,caption:"",changedOwner:false)
  }
  var previousFrame = -1
  let began=ProcessInfo.processInfo.systemUptime
  var step=0,last="",since=0.0,events=[[String:Any]]()
  var direction=0,lastTurn=0.0
  var timer:Timer?
  recorder.onStart={
    since=ProcessInfo.processInfo.systemUptime
    timer=Timer.scheduledTimer(withTimeInterval:0.012,repeats:true){ clock in
      let now=ProcessInfo.processInfo.systemUptime
      require(now-began<75,"recording stalled")
      guard let pose=player.pose else{return}
      let id=library.clips[pose.request.key]!.film!.id
      let changed=last != pose.request.key
      let wrapped = !changed && pose.frame < previousFrame
      previousFrame=pose.frame
      if changed || wrapped {
        last=pose.request.key
        events.append(["action":last,"seconds":now-since,"frame":pose.frame,"loop":wrapped])
      }
      func mark(_ name:String) {
        events.append(["request":name,"seconds":now-since,"duringFrame":pose.frame])
      }
      switch scene {
      case .request:
        if step==0 && now-since>1 {
          mark(featured)
          require(h.performClip(featured,speak:false),"start featured");step=1
        } else if step==1 && last==featured && pose.frame>=min(83,library.clips[featured]!.frames/2) {
          mark(next)
          require(h.performClip(next,speak:false),"queue second show");step=2
        } else if step==2 && last==next {step=3}
      case .gaze:
        if step==0 && now-since>0.8 && now-lastTurn>1.3 {
          let previous=library.clips[pose.request.key]!.film!
          if direction==0 || (previous.gazeIndex==direction-1 && pose.frame >= (previous.sustain?.first ?? 0)) {
            let box=win.frame
            let angle=Double(direction)*Double.pi/8
            let target=direction==16 ? CGPoint(x:box.midX,y:box.midY) :
              CGPoint(x:box.midX+sin(angle)*box.width,y:box.midY+cos(angle)*box.width)
            mark(direction==16 ? "release" : "sector "+String(direction))
            h.sprite.look(toward:target)
            if direction==16 {step=3}
            direction+=1;lastTurn=now
          }
        }
      case .sleep:
        if step==0 && now-since>1 {mark("sleep");h.toggleSleep();step=1}
        else if step==1 && id=="nap" && wrapped {mark("wake");h.toggleSleep();step=3}
      case .work:
        if step==0 && now-since>1 {mark("working");work("working");step=1}
        else if step==1 && id=="work" && wrapped {
          mark("waiting-for-approval");work("waiting-for-approval");step=2
        } else if step==2 && id=="wait" && wrapped {
          mark("success");work("success");step=5
        } else if step==5 && id=="success" && pose.frame>=12 {
          mark("idle");work("idle");step=3
        }
      }
      if step==3 && last==idle {step=4;since=now}
      else if step==4 && now-since>1 {
        clock.invalidate()
        try! JSONSerialization.data(withJSONObject:events,options:[.prettyPrinted,.sortedKeys])
          .write(to:destination.deletingPathExtension().appendingPathExtension("json"))
        Task {
          do {try await recorder.stop()}
          catch {fatalError(error.localizedDescription)}
        }
      }
    }
  }
  Task { @MainActor in
    do {try await recorder.start(win,destination,624,624)}
    catch {fatalError(error.localizedDescription)}
  }
  withExtendedLifetime((h,recorder,timer)){app.run()}
}
