import AVFoundation
import CoreGraphics
import Foundation
import simd

// The compact track is shared by macOS, the web stage and the Windows port.
// One hardware decode supplies premultiplied colour (top) and coverage (bottom).
// Never multiply the colour by alpha a second time. The original 2K HEVC
// alpha track is available from the library for full-size viewing/export.
struct FilmFrame {
  let image: CGImage
  let pixels: Data
  let side: Int
  static let space = CGColorSpace(name:CGColorSpace.sRGB)!
  static let format = CGBitmapInfo.byteOrder32Little.union(
    CGBitmapInfo(rawValue:CGImageAlphaInfo.premultipliedFirst.rawValue))
  init?(_ data:Data, _ width:Int) {
    guard let provider=CGDataProvider(data:data as CFData),
          let bitmap=CGImage(width:width,height:width,bitsPerComponent:8,bitsPerPixel:32,
                             bytesPerRow:4*width,space:Self.space,bitmapInfo:Self.format,
                             provider:provider,decode:nil,shouldInterpolate:true,intent:.defaultIntent)
    else {return nil}
    pixels=data;side=width;image=bitmap
  }
  init?(_ buffer:CVPixelBuffer) {
    let w=CVPixelBufferGetWidth(buffer)
    guard w==640, CVPixelBufferGetHeight(buffer)==w*2,
          CVPixelBufferGetPixelFormatType(buffer)==kCVPixelFormatType_32BGRA,
          CVPixelBufferLockBaseAddress(buffer,.readOnly)==kCVReturnSuccess else {return nil}
    defer {CVPixelBufferUnlockBaseAddress(buffer,.readOnly)}
    guard let src=CVPixelBufferGetBaseAddress(buffer) else {return nil}
    let stride=CVPixelBufferGetBytesPerRow(buffer)
    var data=Data(count:w*w*4)
    data.withUnsafeMutableBytes { (raw: UnsafeMutableRawBufferPointer) in
      typealias Bytes=SIMD16<UInt8>
      let repeatGray=Bytes(1,1,1,1,5,5,5,5,9,9,9,9,13,13,13,13)
      let alpha=Bytes(0,0,0,255,0,0,0,255,0,0,0,255,0,0,0,255)
      for y in 0..<w {
        let rgb=src.advanced(by:y*stride).assumingMemoryBound(to:Bytes.self)
        let mask=src.advanced(by:(w+y)*stride).assumingMemoryBound(to:Bytes.self)
        let dst=raw.baseAddress!.advanced(by:y*w*4).assumingMemoryBound(to:Bytes.self)
        for i in 0..<(w/4) {
          let coverage=mask[i][repeatGray]
          dst[i]=simd_min(rgb[i] | alpha,coverage)
        }
      }
    }
    self.init(data,w)
  }
  func hit(_ u:CGFloat, _ v:CGFloat) -> Bool {
    guard (0..<1).contains(u),(0..<1).contains(v) else{return false}
    return pixels[(Int(v*Double(side))*side+Int(u*Double(side)))*4+3]>30
  }
}

// One bounded asynchronous reader for a contiguous run. A second reader
// may be primed at an upcoming cut, so the join does not block AppKit.
final class FilmReader {
  let key:String, first:Int
  private let url:URL, count:Int
  private let lock=NSLock()
  private static let queue=DispatchQueue(label:"pet.film.decode",qos:.userInitiated)
  private var queue=[FilmFrame]()
  private var head:Int, stopped=false, pumping=false
  private var failure:String?
  private var reader:AVAssetReader?, output:AVAssetReaderTrackOutput?
  init(key:String,url:URL,frame:Int,count:Int) {
    self.key=key; self.url=url; first=frame;head=frame;self.count=count
    lock.lock(); refillLocked(); lock.unlock()
  }
  deinit {reader?.cancelReading()}
  func matches(_ pos:FilmPosition)->Bool {
    lock.lock();defer{lock.unlock()}
    return !stopped && key==pos.request.key && head==pos.frame
  }
  func cancel() {
    lock.lock();stopped=true;queue.removeAll();lock.unlock()
  }
  func take() throws -> FilmFrame? {
    lock.lock();defer{lock.unlock()}
    if !queue.isEmpty {
      let value=queue.removeFirst();head+=1;refillLocked();return value
    }
    if let failure {throw NSError(domain:"Film",code:1,userInfo:[NSLocalizedDescriptionKey:failure])}
    return nil
  }
  private func refillLocked() {
    guard !pumping,!stopped,failure==nil,queue.count<4,head+queue.count<count else {return}
    pumping=true
    Self.queue.async { [weak self] in
      guard let self else{return}
      while true {
        self.lock.lock()
        let index=self.head+self.queue.count
        if self.stopped || self.queue.count>=4 || index>=self.count {
          self.pumping=false;self.lock.unlock();break
        }
        self.lock.unlock()
        do {
          let frame=try autoreleasepool {try self.decode(index)}
          self.lock.lock();self.queue.append(frame);self.lock.unlock()
        } catch {
          self.lock.lock();self.failure=error.localizedDescription;self.pumping=false;self.lock.unlock();break
        }
      }
    }
  }
  private func decode(_ index:Int) throws -> FilmFrame {
    let invalid=NSError(domain:"Film",code:2,userInfo:[NSLocalizedDescriptionKey:"视频轨道或帧时间不匹配"])
    if reader==nil {
      let asset=AVURLAsset(url:url)
      guard let track=asset.tracks(withMediaType:.video).first,track.naturalSize==CGSize(width:640,height:1280) else {throw invalid}
      let r=try AVAssetReader(asset:asset)
      let out=AVAssetReaderTrackOutput(track:track,outputSettings:[
        kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,
        kCVPixelBufferIOSurfacePropertiesKey as String:[:] as [String:Any]])
      out.alwaysCopiesSampleData=false
      guard r.canAdd(out) else {throw invalid}
      r.add(out)
      r.timeRange=CMTimeRange(start:CMTime(value:Int64(first),timescale:24),duration:.positiveInfinity)
      guard r.startReading() else {throw r.error ?? invalid}
      reader=r;output=out
    }
    while let sample=output?.copyNextSampleBuffer() {
      let seconds=CMSampleBufferGetPresentationTimeStamp(sample).seconds
      guard seconds.isFinite else { throw invalid }
      let actual=(seconds*24).rounded()
      if actual<Double(index) {continue}
      guard actual==Double(index),let buffer=CMSampleBufferGetImageBuffer(sample),
            let result=FilmFrame(buffer) else {throw invalid}
      return result
    }
    throw reader?.error ?? invalid
  }
}
