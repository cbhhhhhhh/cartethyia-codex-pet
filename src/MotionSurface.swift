import AppKit
import QuartzCore

// Core Animation owns the display clock. There is no per-pixel texture morph or per-frame AppKit timer.
final class MotionSurface {
  private let stage=CALayer()
  private weak var installed:MotionPlan?
  private var reduced=false
  func stop(){stage.sublayers=nil;stage.removeFromSuperlayer();installed=nil}
  func resize(in parent:CALayer,size:CGSize){
    stage.bounds=CGRect(x:0,y:0,width:288,height:312);stage.anchorPoint = .zero;stage.position = .zero
    stage.setAffineTransform(CGAffineTransform(scaleX:size.width/288,y:size.height/312))
    if stage.superlayer !== parent {parent.addSublayer(stage)}
  }
  func show(_ plan:MotionPlan,in parent:CALayer,size:CGSize){
    CATransaction.begin();CATransaction.setDisableActions(true);defer{CATransaction.commit()}
    resize(in:parent,size:size)
    let still=NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
    if installed === plan && still==reduced{return}
    reduced=still
    installed=plan;stage.sublayers=nil
    let now=ProcessInfo.processInfo.systemUptime
    let local=stage.convertTime(CACurrentMediaTime(),from:nil)-(now-plan.start)
    let first=plan.first,cycle=plan.cycle
    var keys=first.keys
    if let cycle{keys.append(contentsOf:cycle.keys.filter{!keys.contains($0)})}
    let joined=keys.contains("forearm0")
    let armNames=["upper1","forearm1","upper0","forearm0"]
    var arms=[String:CALayer]()
    func depth(_ key:String)->Int{
      if key.hasSuffix(".parasol"){return -1}
      if key=="arm1"{return 40};if key=="yoke1"{return 41}
      if key=="arm0"{return 44};if key=="yoke0"{return 45}
      if keys.contains("arm0") && key.hasSuffix(".violin"){return 42}
      if keys.contains("arm0") && key.hasSuffix(".fiddlebow"){return 43}
      if joined,let n=armNames.firstIndex(of:key){return 40+n}
      let names=["hair","thigh1","shin1","thigh0","shin0","body","frontShin1","foot1","frontShin0","foot0","upper1","upper0","head","sleeve1","sleeve0"]
      if let n=names.firstIndex(of:key){return n}
      if key=="hand1"{return 31};if key=="hand0"{return 32};return 18+(Int(String(key.dropFirst().prefix(1))) ?? 0)
    }
    for key in keys.sorted(by:{depth($0)<depth($1)}){
      let i=first.keys.firstIndex(of:key),ci=cycle?.keys.firstIndex(of:key)
      guard let texName=i.map({first.textures[$0]}) ?? ci.flatMap({cycle?.textures[$0]}),
            let tex=plan.textures[texName] else{continue}
      let layer=CALayer();layer.name=key;layer.contents=tex.image;layer.contentsGravity = .resize
      layer.minificationFilter = .trilinear;layer.magnificationFilter = .linear
      layer.anchorPoint = CGPoint(x:tex.pivot.x,y:1-tex.pivot.y)
      let ref=i.map{first.sample($0,first.seconds * 0.5)} ?? cycle!.sample(ci!,cycle!.seconds * 0.5)
      layer.bounds=CGRect(x:0,y:0,width:max(0.1,ref.width),height:max(0.1,ref.height))
      let prop=key.hasPrefix("p") && key.contains(".")
      var mask:CALayer?
      if prop || key.hasPrefix("thigh") || key.hasPrefix("frontShin") {
        let m=CALayer();m.backgroundColor=NSColor.white.cgColor;m.anchorPoint=CGPoint(x:0.5,y:0)
        m.bounds=layer.bounds;m.position=CGPoint(x:layer.bounds.midX,y:0);layer.mask=m;mask=m
      }
      if joined,armNames.contains(key),let side=key.last {
        let name="arm"+String(side)
        if arms[name]==nil{
          let arm=CALayer();arm.name=name;arm.anchorPoint = .zero;arm.position = .zero
          arm.bounds=stage.bounds;stage.addSublayer(arm);arms[name]=arm
        }
        arms[name]?.addSublayer(layer)
      }else{stage.addSublayer(layer)}
      let final=still ? i.map{first.sample($0,first.seconds * 0.46)} : (cycle.flatMap {s in ci.map{s.sample($0,s.seconds)}} ?? i.map{first.sample($0,first.seconds)})
      if let f=final {
        layer.position=CGPoint(x:f.x,y:312-f.y);layer.setValue(-f.angle * .pi/180,forKeyPath:"transform.rotation.z")
        if tex.cells>1{layer.contentsRect=tex.layerRect(f.cell)}
        mask?.setValue(f.reveal,forKeyPath:"transform.scale.y")
      }else{mask?.setValue(0,forKeyPath:"transform.scale.y")}
      if still{continue}
      if let i,now<plan.start+first.seconds{animate(layer,mask,tex,first,i,at:local,repeatForever:false)}
      if let cycle,let ci {animate(layer,mask,tex,cycle,ci,at:local+first.seconds,repeatForever:true)}
    }
  }
  private func animate(_ target:CALayer,_ mask:CALayer?,_ tex:MotionTexture,_ s:MotionSection,_ slot:Int,at start:Double,repeatForever:Bool){
    let n=s.count
    func add(_ layer:CALayer,_ path:String,_ values:[Any],_ indices:[Int],discrete:Bool=false){
      guard !values.isEmpty else{return}
      let k=CAKeyframeAnimation(keyPath:path);k.values=values
      k.keyTimes=indices.map{NSNumber(value:Double($0)/Double(n-1))}
      k.calculationMode=discrete ? .discrete:.linear;k.duration=s.seconds;k.beginTime=start
      k.repeatCount=repeatForever ? .infinity:0
      // Future looping tracks do not mask the entry bridge.
      layer.add(k,forKey:path+(repeatForever ? ".cycle":".entry"))
    }
    var xs=[Double](),ys=[Double](),angles=[Double](),sizes=[Double](),show=[Double](),cels=[Int]()
    for i in 0..<n{
      xs.append(s.value(slot,i,0));ys.append(312-s.value(slot,i,1))
      var a = -s.value(slot,i,2) * .pi/180
      if let prev=angles.last{while a-prev > .pi{a-=2 * .pi};while a-prev < -.pi{a+=2 * .pi}}
      angles.append(a);sizes.append(s.value(slot,i,3)/target.bounds.width);show.append(s.value(slot,i,5));cels.append(Int(s.value(slot,i,6)))
    }
    // Bound deviation from every original 60 Hz key. A straight passage can use just its endpoints.
    func knots(_ cols:[[Double]],_ epsilon:Double)->[Int] {
      var picked=[0],stack=[(0,n-1)]
      while let (a,b)=stack.popLast(){
        var worst=epsilon,split=a
        if b>a+1{for i in a+1..<b {
          let u=Double(i-a)/Double(b-a)
          for c in cols{let d=abs(c[i]-((1-u)*c[a]+u*c[b]));if d>worst{worst=d;split=i}}
        }}
        if split>a{stack.append((split,b));stack.append((a,split))}else{picked.append(b)}
      };return picked
    }
    let pos=knots([xs,ys],0.045)
    add(target,"position",pos.map{NSValue(point:CGPoint(x:xs[$0],y:ys[$0]))},pos)
    let turns=knots([angles],0.0012);add(target,"transform.rotation.z",turns.map{NSNumber(value:angles[$0])},turns)
    if let mask{
      let k=knots([show],0.003);add(mask,"transform.scale.y",k.map{NSNumber(value:show[$0])},k)
      if let low=sizes.min(),let high=sizes.max(),high-low>0.001{
        let z=knots([sizes],0.002);add(target,"transform.scale",z.map{NSNumber(value:sizes[$0])},z)
      }
    }
    if tex.cells>1{
      var k=[0];for i in 1..<n-1 where cels[i] != cels[i-1]{k.append(i)};k.append(n-1)
      add(target,"contentsRect",k.map{NSValue(rect:tex.layerRect(cels[$0]))},k,discrete:true)
    }
  }
}

