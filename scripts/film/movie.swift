import Foundation
import AVFoundation
import VideoToolbox
import CoreVideo

// Store BGRA as premultiplied pixels on both sides of the AVFoundation round trip.
struct Failure: Error,CustomStringConvertible { var description:String; init(_ s:String){description=s} }
func emit(_ s:String) { FileHandle.standardError.write(Data((s+"\n").utf8)) }
let args = CommandLine.arguments
func write(_ file:URL, _ w:Int, _ h:Int, _ fps:Int32) throws {
    let writer=try AVAssetWriter(outputURL:file,fileType:.mov)
    let compression:[String:Any]=[AVVideoQualityKey:Double(ProcessInfo.processInfo.environment["FILM_QUALITY"] ?? "0.63")!, AVVideoMaxKeyFrameIntervalKey:24,
       kVTCompressionPropertyKey_TargetQualityForAlpha as String:0.85,
       kVTCompressionPropertyKey_AlphaChannelMode as String:kVTAlphaChannelMode_PremultipliedAlpha]
    let settings:[String:Any]=[AVVideoCodecKey:AVVideoCodecType.hevcWithAlpha,AVVideoWidthKey:w,AVVideoHeightKey:h,
       AVVideoCompressionPropertiesKey:compression,
       AVVideoColorPropertiesKey:[AVVideoColorPrimariesKey:AVVideoColorPrimaries_ITU_R_709_2,
                                 AVVideoTransferFunctionKey:AVVideoTransferFunction_ITU_R_709_2,
                                 AVVideoYCbCrMatrixKey:AVVideoYCbCrMatrix_ITU_R_709_2]]
    let input=AVAssetWriterInput(mediaType:.video,outputSettings:settings)
    let attrs:[String:Any]=[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,kCVPixelBufferWidthKey as String:w,kCVPixelBufferHeightKey as String:h,kCVPixelBufferIOSurfacePropertiesKey as String:[:] as [String:Any]]
    let adapter=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:input,sourcePixelBufferAttributes:attrs)
    writer.add(input)
    guard writer.startWriting() else {throw writer.error ?? Failure("cannot start encoder")}
    writer.startSession(atSourceTime:.zero)
    let size=w*h*4
    var count:Int64=0
    while true {
        var data=Data()
        while data.count<size {
            let more=FileHandle.standardInput.readData(ofLength:size-data.count)
            if more.isEmpty {break}
            data.append(more)
        }
        if data.isEmpty {break}
        guard data.count==size else {throw Failure("truncated frame")}
        try autoreleasepool {
            while !input.isReadyForMoreMediaData {
                if writer.status != .writing {throw writer.error ?? Failure("encoder ended early")}
                Thread.sleep(forTimeInterval:0.003)
            }
            var pixel:CVPixelBuffer?
            guard let pool=adapter.pixelBufferPool, CVPixelBufferPoolCreatePixelBuffer(nil,pool,&pixel)==kCVReturnSuccess, let pixel else {throw Failure("pixel pool")}
            CVBufferSetAttachment(pixel,kCVImageBufferAlphaChannelModeKey,kCVImageBufferAlphaChannelMode_PremultipliedAlpha,.shouldPropagate)
            CVPixelBufferLockBaseAddress(pixel,[])
            let stride=CVPixelBufferGetBytesPerRow(pixel)
            let dest=CVPixelBufferGetBaseAddress(pixel)!
            data.withUnsafeBytes { (p:UnsafeRawBufferPointer) in
                for y in 0..<h {memcpy(dest.advanced(by:y*stride),p.baseAddress!.advanced(by:y*w*4),w*4)}
            }
            CVPixelBufferUnlockBaseAddress(pixel,[])
            guard adapter.append(pixel,withPresentationTime:CMTime(value:count,timescale:fps)) else {throw writer.error ?? Failure("append")}
            count+=1
        }
    }
    guard count>0 else {throw Failure("empty movie")}
    writer.endSession(atSourceTime:CMTime(value:count,timescale:fps))
    input.markAsFinished()
    let done=DispatchSemaphore(value:0)
    writer.finishWriting {done.signal()}
    done.wait()
    guard writer.status == .completed else {throw writer.error ?? Failure("encode failed")}
    emit("encoded \(count) frames")
}
func decode(_ file:URL) throws {
    let a=AVURLAsset(url:file)
    guard let t=a.tracks(withMediaType:.video).first else {throw Failure("no video")}
    let reader=try AVAssetReader(asset:a)
    let o=AVAssetReaderTrackOutput(track:t,outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
    o.alwaysCopiesSampleData=false
    reader.add(o)
    guard reader.startReading() else {throw reader.error ?? Failure("reader")}
    var count=0
    var last = -1.0
    var minA=255,maxA=0,nonempty=0
    while let sample=o.copyNextSampleBuffer() {
        try autoreleasepool {
            let pts=CMSampleBufferGetPresentationTimeStamp(sample).seconds
            guard pts>last else {throw Failure("non-monotonic time")}
            last=pts
            guard let p=CMSampleBufferGetImageBuffer(sample) else {throw Failure("no frame")}
            CVPixelBufferLockBaseAddress(p,.readOnly)
            defer {CVPixelBufferUnlockBaseAddress(p,.readOnly)}
            let b=CVPixelBufferGetBaseAddress(p)!.assumingMemoryBound(to:UInt8.self)
            let w=CVPixelBufferGetWidth(p),h=CVPixelBufferGetHeight(p),s=CVPixelBufferGetBytesPerRow(p)
            var data=Data(capacity:w*h*4)
            var hasClear=false,hasOpaque=false
            for y in 0..<h {
                let row=b.advanced(by:y*s)
                data.append(row,count:w*4)
                for x in 0..<w {
                    let alpha=Int(row[4*x+3])
                    if alpha==0 {hasClear=true}; if alpha==255 {hasOpaque=true}
                    minA=min(minA,alpha);maxA=max(maxA,alpha)
                }
            }
            if hasClear && hasOpaque {nonempty+=1}
            if !args.contains("--check") {FileHandle.standardOutput.write(data)}
            count+=1
        }
    }
    guard reader.status == .completed else {throw reader.error ?? Failure("partial decode")}
    emit("decoded \(count) frames, \(t.naturalSize), fps \(t.nominalFrameRate), alpha \(minA)...\(maxA), transparent and opaque pixels in \(nonempty) frames, duration \(a.duration.seconds)")
    if count==0 || nonempty != count {throw Failure("missing alpha")}
}
let file=URL(fileURLWithPath:args[2])
do {
    if args[1]=="encode" {try write(file,Int(args[3])!,Int(args[4])!,Int32(args[5])!)}
    else {try decode(file)}
} catch {emit("\(error)");exit(1)}
