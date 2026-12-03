import AppKit
import AVFoundation
import CoreVideo

// A frame-accurate export of the production renderer also works while the user's screen is locked.
func exportPerformance(_ output:URL, single:Bool, actors:[Sprite], titles:[String], cues:[[String]]) throws {
  let width=single ? 680:1120, height=single ? 650:800
  let writer=try AVAssetWriter(outputURL:output,fileType:.mp4)
  let input=AVAssetWriterInput(mediaType:.video,outputSettings:[
    AVVideoCodecKey:AVVideoCodecType.h264, AVVideoWidthKey:width, AVVideoHeightKey:height,
    AVVideoCompressionPropertiesKey:[AVVideoAverageBitRateKey:single ? 5_000_000:8_000_000,
      AVVideoExpectedSourceFrameRateKey:60, AVVideoMaxKeyFrameIntervalKey:60]])
  input.expectsMediaDataInRealTime=false
  let adapter=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:input,sourcePixelBufferAttributes:[
    kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,
    kCVPixelBufferWidthKey as String:width,kCVPixelBufferHeightKey as String:height,
    kCVPixelBufferCGImageCompatibilityKey as String:true,kCVPixelBufferCGBitmapContextCompatibilityKey as String:true])
  guard writer.canAdd(input) else{throw NSError(domain:"Video input",code:1)}
  writer.add(input)
  guard writer.startWriting() else{throw writer.error ?? NSError(domain:"Video writer",code:1)}
  writer.startSession(atSourceTime:.zero)
  let base=ProcessInfo.processInfo.systemUptime
  var subtitles=actors.map{_ in "空手待机"}
  let events:[(Double,Int)]=single ? [(0.65,0),(7.78,-1),(8.78,0),(12.11,1),(16.8,-1)] : [(0.65,0),(2.7,1),(6.45,-1)]
  var next=0
  let length=single ? 18.05:7.70
  for sprite in actors {_=sprite.motionBook!.cue("@idle",loop:true,at:base-3)}
  let ink=NSColor(srgbRed:0.24,green:0.21,blue:0.19,alpha:1)
  let bg=NSColor(srgbRed:0.97,green:0.955,blue:0.925,alpha:1).cgColor
  let para=NSMutableParagraphStyle();para.alignment = .center
  func label(_ text:String,_ rect:CGRect,_ size:CGFloat){
    (text as NSString).draw(in:rect,withAttributes:[.font:NSFont.systemFont(ofSize:size,weight:.medium),.paragraphStyle:para,.foregroundColor:ink])
  }
  guard let pool=adapter.pixelBufferPool else{throw NSError(domain:"Pixel buffer pool",code:1)}
  for frame in 0..<Int((length*60).rounded()){
    let time=Double(frame)/60
    // A standalone MotionBook has no Host timer to resume idle after a one-shot.
    for i in actors.indices {
      guard let book=actors[i].motionBook, let plan=book.plan, !plan.loop else { continue }
      let end=plan.start+plan.first.seconds
      if base+time >= end {
        guard book.cue("@idle",loop:true,at:end) != nil else {throw NSError(domain:"Resume idle",code:1)}
        subtitles[i]="空手待机"
      }
    }
    while next<events.count && time+0.000001>=events[next].0{
      let (when,index)=events[next]
      for i in actors.indices {
        let key=index<0 ? "@idle":cues[i][index]
        let book=actors[i].motionBook!
        if index>=0 || book.plan?.key != key {
          guard book.cue(key,loop:index<0,at:base+when) != nil else{throw NSError(domain:key,code:1)}
        }
        subtitles[i]=index<0 ? "空手待机":key
      }
      next+=1
    }
    while !input.isReadyForMoreMediaData {
      if writer.status == .failed {throw writer.error ?? NSError(domain:"Video stalled",code:1)}
      Thread.sleep(forTimeInterval:0.004)
    }
    try autoreleasepool {
      var raw:CVPixelBuffer?
      guard CVPixelBufferPoolCreatePixelBuffer(nil,pool,&raw)==kCVReturnSuccess,let px=raw else{throw NSError(domain:"Allocate frame",code:1)}
      CVPixelBufferLockBaseAddress(px,[])
      do{
        defer{CVPixelBufferUnlockBaseAddress(px,[])}
        let info=CGBitmapInfo.byteOrder32Little.rawValue | CGImageAlphaInfo.premultipliedFirst.rawValue
        let ctx=CGContext(data:CVPixelBufferGetBaseAddress(px),width:width,height:height,bitsPerComponent:8,
          bytesPerRow:CVPixelBufferGetBytesPerRow(px),space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:info)!
        NSGraphicsContext.saveGraphicsState();NSGraphicsContext.current=NSGraphicsContext(cgContext:ctx,flipped:false)
        defer{NSGraphicsContext.restoreGraphicsState()}
        ctx.setFillColor(bg);ctx.fill(CGRect(x:0,y:0,width:width,height:height))
        for i in actors.indices {
          let w=single ? 453:239,h=single ? 491:259
          let x=single ? (width-w)/2:(i%4)*274+(i<4 ? 26:161),y=single ? 55:(i<4 ? 465:80)
          actors[i].motionBook!.plan!.draw(in:ctx,rect:CGRect(x:x,y:y,width:w,height:h),at:base+time)
          label(titles[i],CGRect(x:x,y:y+h+5,width:w,height:single ? 42:30),single ? 25:18)
          label(subtitles[i],CGRect(x:x-13,y:y-36,width:w+26,height:single ? 34:28),single ? 19:15)
        }
      }
      guard adapter.append(px,withPresentationTime:CMTime(value:Int64(frame),timescale:60)) else{throw writer.error ?? NSError(domain:"Write frame",code:1)}
    }
  }
  input.markAsFinished()
  let done=DispatchSemaphore(value:0)
  writer.finishWriting{done.signal()}
  done.wait()
  if writer.status != .completed {throw writer.error ?? NSError(domain:"Finalize video",code:1)}
}
