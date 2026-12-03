import AppKit
import ImageIO
import JavaScriptCore
import QuartzCore

// Character packs contain only JSON and painted textures. The solver always comes from the app.
private let motionVM = JSVirtualMachine()!
private struct PuppetDescriptor: Decodable {
  struct Part: Decodable { let size, pivot: [Double], rect: [Int]; let artAngle: Double }
  struct Action: Decodable { let seconds: Double }
  struct ArmGrid: Decodable { let step: Double; let limit,columns,count: Int }
  struct Leg: Decodable { let thigh, shin: Double; let sole: [[Double]] }
  let version, headCells: Int, legs: [Leg]?, integratedArms: Bool?, armCels: ArmGrid?
  let parts: [String:Part], objects: [String:[Int]], actions: [String:Action]
}
private func motionImage(_ url:URL, root:URL) -> CGImage? {
  let resolved=url.resolvingSymlinksInPath()
  guard resolved.path.hasPrefix(root.resolvingSymlinksInPath().path+"/"),
        let s=CGImageSourceCreateWithURL(resolved as CFURL,nil),
        let p=CGImageSourceCopyPropertiesAtIndex(s,0,nil) as? [CFString:Any],
        let w=p[kCGImagePropertyPixelWidth] as? Int,let h=p[kCGImagePropertyPixelHeight] as? Int,
        w>0,h>0,w<=16384,h<=8192,w*h<=8_388_608 else {return nil}
  return CGImageSourceCreateImageAtIndex(s,0,[kCGImageSourceShouldCacheImmediately:true] as CFDictionary)
}
final class MotionTexture {
  let image:CGImage, pivot:CGPoint, cells:Int, columns:Int, rows:Int
  private lazy var alpha=SpriteAlpha(image)
  private var crops=[Int:CGImage]()
  init(_ image:CGImage,_ pivot:CGPoint,_ cells:Int=1,columns:Int?=nil){
    self.image=image;self.pivot=pivot;self.cells=cells;self.columns=columns ?? cells
    self.rows=(cells+self.columns-1)/self.columns
  }
  // AppKit's unflipped CALayer reads the atlas from its bottom edge. ImageIO,
  // the hit mask and Canvas use the top edge; convert between them here.
  func layerRect(_ cell:Int)->CGRect {
    let i=max(0,min(cells-1,cell))
    return CGRect(x:Double(i%columns)/Double(columns),y:Double(rows-1-i/columns)/Double(rows),
                  width:1/Double(columns),height:1/Double(rows))
  }
  func frame(_ cell:Int)->CGImage {
    if cells==1{return image}
    let i=max(0,min(cells-1,cell))
    if let existing=crops[i]{return existing}
    let w=image.width/columns,h=image.height/rows
    let rect=CGRect(x:(i%columns)*w,y:(i/columns)*h,width:w,height:h)
    guard let cut=image.cropping(to:rect) else{return image}
    crops[i]=cut
    return cut
  }
  func contains(_ nx:Double,_ ny:Double,cell:Int)->Bool {
    guard (0..<1).contains(nx),(0..<1).contains(ny),let alpha else {return false}
    let i=max(0,min(cells-1,cell)),w=image.width/columns,h=image.height/rows
    return alpha.contains(x:(i%columns)*w+Int(nx*Double(w)),y:(i/columns)*h+Int(ny*Double(h)))
  }
}
struct MotionSample {
  var x:Double, y:Double, angle:Double, width:Double, height:Double, reveal:Double, cell:Int
}
struct MotionSection {
  let keys:[String],textures:[String],values:[Float],count:Int,seconds:Double
  var stride:Int {keys.count*7}
  func value(_ slot:Int,_ tick:Int,_ c:Int)->Double {Double(values[tick*stride+slot*7+c])}
  func sample(_ slot:Int,_ t:Double)->MotionSample{
    let k=min(Double(count-1),max(0,t/seconds*Double(count-1)))
    let a=Int(k),b=min(a+1,count-1),f=k-Double(a)
    func v(_ c:Int)->Double{
      let x=value(slot,a,c),y=value(slot,b,c)
      var d=y-x
      if c==2{d=d.truncatingRemainder(dividingBy:360);if d>180{d-=360};if d < -180{d+=360}}
      return x+f*d
    }
    return MotionSample(x:v(0),y:v(1),angle:v(2),width:v(3),height:v(4),reveal:v(5),cell:Int(value(slot,a,6).rounded()))
  }
}
final class MotionPlan {
  let textures:[String:MotionTexture], first:MotionSection,cycle:MotionSection?,start:Double,key:String,loop:Bool
  let wallStartMilliseconds:Int64
  init(_ book:MotionBook,_ first:MotionSection,_ cycle:MotionSection?,_ start:Double,_ key:String,_ loop:Bool){
    self.wallStartMilliseconds=Int64(((Date().timeIntervalSince1970 + (start-ProcessInfo.processInfo.systemUptime))*1000).rounded())
    self.textures=book.textures;self.first=first;self.cycle=cycle;self.start=start;self.key=key;self.loop=loop
  }
  func section(at now:Double)->(MotionSection,Double){
    let elapsed=max(0,now-start)
    if elapsed>=first.seconds,let c=cycle{return (c,(elapsed-first.seconds).truncatingRemainder(dividingBy:c.seconds))}
    return (first,min(elapsed,first.seconds))
  }
  func presentation(at now:Double)->(MotionSection,Double){
    NSWorkspace.shared.accessibilityDisplayShouldReduceMotion ? (first,first.seconds * 0.46):section(at:now)
  }
  func contains(_ p:CGPoint,at now:Double)->Bool {
    let (s,t)=presentation(at:now)
    for i in s.keys.indices.reversed(){
      let f=s.sample(i,t)
      guard f.reveal>0.001,f.width>0,f.height>0,let tex=textures[s.textures[i]] else{continue}
      let a=f.angle * .pi/180,dx=p.x-f.x,dy=p.y-f.y
      let u=(dx*cos(a)+dy*sin(a))/f.width+tex.pivot.x
      let v=(-dx*sin(a)+dy*cos(a))/f.height+tex.pivot.y
      if v>=1-f.reveal && tex.contains(u,v,cell:f.cell){return true}
    };return false
  }
  // Also used by exports, accessibility snapshots and a detached presentation before its layer attaches.
  func draw(in ctx:CGContext, rect:CGRect, at now:Double){
    let (s,t)=presentation(at:now)
    ctx.saveGState();defer{ctx.restoreGState()}
    ctx.translateBy(x:rect.minX,y:rect.maxY);ctx.scaleBy(x:rect.width/288,y:-rect.height/312)
    ctx.interpolationQuality = .high
    for i in s.keys.indices {
      let f=s.sample(i,t)
      guard f.reveal>0.0001,f.width>0,f.height>0,let tex=textures[s.textures[i]] else{continue}
      ctx.saveGState()
      ctx.translateBy(x:f.x,y:f.y);ctx.rotate(by:f.angle * .pi/180)
      ctx.translateBy(x:-tex.pivot.x*f.width,y:-tex.pivot.y*f.height)
      ctx.clip(to:CGRect(x:0,y:(1-f.reveal)*f.height,width:f.width,height:f.reveal*f.height))
      ctx.translateBy(x:0,y:f.height);ctx.scaleBy(x:1,y:-1)
      ctx.draw(tex.frame(f.cell),in:CGRect(x:0,y:0,width:f.width,height:f.height))
      ctx.restoreGState()
    }
  }
}
final class MotionBook {
  private let context:JSContext,actor:JSValue
  let textures:[String:MotionTexture]
  private let descriptor:PuppetDescriptor
  private var cached:[String:MotionSection]=[:],recent=[String]()
  private(set) var plan:MotionPlan?
  static let scripts: [String]? = {
    let app=Bundle.main.bundleURL
    let web=app.pathExtension=="app" ? app.appendingPathComponent("Contents/Resources/web") :
      URL(fileURLWithPath:#filePath).deletingLastPathComponent().appendingPathComponent("web")
    return try? ["phrases","motion"].map{try String(contentsOf:web.appendingPathComponent($0+".js"),encoding:.utf8)}
  }()
  init?(_ root:URL) {
    let dir=root.appendingPathComponent("motion"),file=dir.appendingPathComponent("rig.json").resolvingSymlinksInPath()
    guard file.path.hasPrefix(root.resolvingSymlinksInPath().path+"/"),
          let bytes=try? Data(contentsOf:file),bytes.count<1_048_576,
          let d=try? JSONDecoder().decode(PuppetDescriptor.self,from:bytes),d.version==1,d.headCells==12,
          d.actions["@idle"] != nil,d.actions.count<=420,d.actions.values.allSatisfy({$0.seconds.isFinite && (0.5...30).contains($0.seconds)}),
          let json=String(data:bytes,encoding:.utf8),let scripts=Self.scripts,
          let atlas=motionImage(dir.appendingPathComponent("body.webp"),root:root),
          let eyes=motionImage(dir.appendingPathComponent("eyes.webp"),root:root),eyes.width%d.headCells==0,
          let props=motionImage(dir.appendingPathComponent("props.webp"),root:root),
          let js=JSContext(virtualMachine:motionVM) else{return nil}
    func crop(_ image:CGImage,_ rect:[Int])->CGImage?{
      guard rect.count==4,rect[0]>=0,rect[1]>=0,rect[2]>0,rect[3]>0,rect[0]<=image.width-rect[2],rect[1]<=image.height-rect[3] else{return nil}
      return image.cropping(to:CGRect(x:rect[0],y:rect[1],width:rect[2],height:rect[3]))
    }
    var images=[String:MotionTexture]()
    let names:Set<String>=["body","head","hair","upper0","upper1","sleeve0","sleeve1","hand0","hand1","thigh0","thigh1","shin0","shin1"]
    var allNames = d.legs == nil ? names : names.union(["foot0","foot1"])
    if d.integratedArms == true {
      allNames.subtract(["sleeve0","sleeve1","hand0","hand1"]);allNames.formUnion(["forearm0","forearm1"])
    }
    if let grid=d.armCels {
      guard d.integratedArms==true,grid.step==1.5,grid.limit==147,grid.count==197,grid.columns==16 else{return nil}
      allNames.subtract(["upper0","upper1","forearm0","forearm1"]);allNames.formUnion(["arm0","arm1","yoke0","yoke1"])
    }
    guard Set(d.parts.keys)==allNames,d.objects.count<=256 else{return nil}
    if let legs=d.legs {
      guard legs.count==2,legs.allSatisfy({ leg in
        (1...100).contains(leg.thigh) && (1...100).contains(leg.shin) && (3...64).contains(leg.sole.count)
          && leg.sole.allSatisfy { $0.count==2 && $0.allSatisfy { (-64...64).contains($0) } }
      }) else{return nil}
    }
    for (name,p) in d.parts {
      guard p.size.count==2,p.pivot.count==2,p.pivot.allSatisfy({(0...1).contains($0)}),
            p.size.allSatisfy({$0.isFinite && (0.1...400).contains($0)}) else{return nil}
      let pivot=CGPoint(x:p.pivot[0],y:p.pivot[1])
      if let grid=d.armCels, name=="arm0" || name=="arm1" {
        let rows=(grid.count+grid.columns-1)/grid.columns
        guard let sheet=motionImage(dir.appendingPathComponent(name+".webp"),root:root),
              sheet.width%grid.columns==0,sheet.height%rows==0,
              p.rect==[0,0,sheet.width/grid.columns,sheet.height/rows] else{return nil}
        images[name]=MotionTexture(sheet,pivot,grid.count,columns:grid.columns)
      }else{
        guard let cut=crop(atlas,p.rect) else{return nil}
        images[name]=MotionTexture(name=="head" ? eyes:cut,pivot,name=="head" ? d.headCells:1)
      }
    }
    for(name,rect) in d.objects {
      guard images[name]==nil,let cut=crop(props,rect) else{return nil}
      images[name]=MotionTexture(cut,CGPoint(x:0.5,y:0.5))
    }
    for script in scripts{js.evaluateScript(script);if js.exception != nil{return nil}}
    guard let parsed=js.objectForKeyedSubscript("JSON")?.invokeMethod("parse",withArguments:[json]),
          let factory=js.objectForKeyedSubscript("PetMotion")?.objectForKeyedSubscript("Motion"),
          let actor=factory.construct(withArguments:[parsed]),!actor.isUndefined,js.exception==nil else{return nil}
    self.context=js;self.actor=actor;descriptor=d;textures=images
  }
  func reset(){plan=nil;cached.removeAll();recent.removeAll()}
  func has(_ key:String)->Bool{descriptor.actions[key] != nil}
  func seconds(_ key:String)->Double?{descriptor.actions[key]?.seconds}
  @discardableResult func cue(_ key:String,loop:Bool,at clock:Double,gaze:Int?=nil)->MotionPlan?{
    guard let d=descriptor.actions[key]?.seconds else{return nil}
    let g:Any=gaze.map{NSNumber(value:$0) as Any} ?? NSNull()
    guard actor.invokeMethod("cue",withArguments:[key,loop,clock,g])?.toBool()==true,
          let state=actor.objectForKeyedSubscript("state") else{return nil}
    let skip=state.objectForKeyedSubscript("skip")?.toDouble() ?? 0
    let len=d-skip
    guard let first=section(start:clock,duration:len,bodyOnly:false) else{return nil}
    let cacheKey=key+"#"+String(gaze ?? -1)
    var cycle:MotionSection?
    if loop {
      if let saved=cached[cacheKey]{cycle=saved}
      else if let baked=section(start:0,duration:d,bodyOnly:true){
        cached[cacheKey]=baked;recent.append(cacheKey)
        if recent.count>4{cached.removeValue(forKey:recent.removeFirst())};cycle=baked
      }
    }
    let value=MotionPlan(self,first,cycle,clock,key,loop);plan=value;return value
  }
  private func section(start:Double,duration:Double,bodyOnly:Bool)->MotionSection?{
    guard let array=actor.invokeMethod("bake",withArguments:[start,duration,60,bodyOnly]),
          context.exception==nil,let ids=actor.objectForKeyedSubscript("assets")?.toArray() as? [[String]],
          ids.count>0,ids.count<=40,ids.allSatisfy({$0.count==2 && textures[$0[1]] != nil}) else{return nil}
    let ctx=context.jsGlobalContextRef,obj=JSValueToObject(ctx,array.jsValueRef,nil)
    let count=JSObjectGetTypedArrayLength(ctx,obj,nil)
    guard count>0,count%(ids.count*7)==0,count<=2_200_000,let bytes=JSObjectGetTypedArrayBytesPtr(ctx,obj,nil) else{return nil}
    let values=Array(UnsafeBufferPointer(start:bytes.assumingMemoryBound(to:Float.self),count:count))
    guard values.allSatisfy({$0.isFinite}) else{return nil}
    return MotionSection(keys:ids.map{$0[0]},textures:ids.map{$0[1]},values:values,count:count/(ids.count*7),seconds:duration)
  }
}

