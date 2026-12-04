import AppKit
import Foundation

func require(_ ok: @autoclosure ()->Bool, _ message:String) {
  if !ok() { FileHandle.standardError.write(Data(("FAILED "+message+"\n").utf8));exit(1) }
}
func run(_ seconds:Double) {
  RunLoop.main.run(until:Date(timeIntervalSinceNow:seconds))
}
let args=CommandLine.arguments
let roleID=ProcessInfo.processInfo.environment["FILM_TEST_ROLE"] ?? "cartethyia"
let root=petDirectory(roleID)
let library=try JSONDecoder().decode(ClipLibrary.self,from:Data(contentsOf:root.appendingPathComponent("pet-plus.json")))
let idle=library.states!["idle"]!
let repertoire=try JSONSerialization.jsonObject(with:Data(contentsOf:root.appendingPathComponent("repertoire.json"))) as! [[String:Any]]
let shows=repertoire.compactMap { row -> String? in
  guard let key=row["title"] as? String,let spec=library.clips[key],spec.system != true else{return nil}
  return key
}
func show(_ preferred:String,_ index:Int)->String {
  if roleID=="cartethyia",let name=library.clips.first(where:{$0.value.film?.id==preferred})?.key {return name}
  return shows[index]
}
let featured=show("violin",0)
let followup=show("write",1)
let finalShow=show("spin",2)
let chaseID=roleID=="cartethyia" ? "car" : "chase"

func auditDirections() {
  let map=Dictionary(uniqueKeysWithValues:library.clips.compactMap { name,clip -> (Int,String)? in
    guard let d=clip.film?.gazeIndex else{return nil}
    return (d,name)
  })
  if map.isEmpty {return}
  require(map.count==16,"direction inventory")
  var attempts=0, direct=0, worst=0
  for i in 0..<16 {
    let a=map[i]!,clip=library.clips[a]!,source=FilmRequest(key:a,mode:.hold)
    for j in [(i+1)%16,(i+15)%16,(i+8)%16] {
      let b=map[j]!,target=FilmRequest(key:b,mode:.hold)
      for f in 0..<clip.frames {
        var t=FilmTimeline(clips:library.clips,idle:idle)
        t.request(source);t.present(t.next);t.observe(FilmPosition(request:source,frame:f))
        t.request(target)
        var count=0
        while t.leaving {
          let end=t.segmentEnd()-1
          require(end>=t.shown!.frame && end<clip.frames,"invalid glance segment")
          while t.shown!.frame<end {
            let pos=t.next
            require(pos.request==source && pos.frame==t.shown!.frame+1,"missed earlier glance exit")
            t.present(pos);count+=1
          }
          let next=t.next
          if next.request==target && next.frame>0 {
            require(clip.film!.gazeJoins?.contains([end,j,next.frame])==true,"unmeasured gaze handoff")
            direct+=1
          }
          t.present(next);count+=1
          require(count<=clip.frames,"stuck turning")
        }
        require(t.shown?.request==target,"wrong destination")
        attempts+=1;worst=max(worst,count)
      }
    }
  }
  print("gaze interruptions",attempts,"direct",direct,"longest exit in frames",worst)
}

func auditJoins() {
  auditDirections()
  for height:CGFloat in [88,176,288] {
    let box=CGRect(origin:.zero,size:FilmPlayer.windowSize(height,film:true))
    require(FilmPlayer.rect(box)==box,"all four movie edges must be on screen")
    require(abs(FilmPlayer.gazeRect(box).height-height)<0.01,"same apparent gaze size")
  }
  var checks=0,maxFrames=0,loops=0
  for (a,clip) in library.clips {
    for mode in [FilmRequest.Mode.hold,.once,.preview] {
      var t=FilmTimeline(clips:library.clips,idle:idle)
      t.request(FilmRequest(key:a,mode:mode))
      for _ in 0..<(clip.frames*2+1) {
        let next=t.next
        require((0..<library.clips[next.request.key]!.frames).contains(next.frame),"frame bounds "+a)
        t.present(next)
      }
      if mode == .once {require(t.wanted==t.idle,"finish "+a)}
      if mode == .hold,let span=clip.film?.sustain {
        require((span[0]..<span[1]).contains(t.shown!.frame),"sustain "+a);loops+=1
      }
    }
    if let cut=clip.film,let travel=cut.travelFrames {
      let distances=(0..<clip.frames).map(cut.distance)
      require(distances[travel[0]]==0 && distances[travel[1]-1]==1,"travel endpoints "+a)
      require(zip(distances,distances.dropFirst()).allSatisfy{$0<=$1},"travel direction "+a)
    }
    // Compare the hardware span scheduler with the one-frame reference
    // at every possible interruption, also inside a sustained performance.
    for f in 0..<clip.frames {
      var slow=FilmTimeline(clips:library.clips,idle:idle)
      let req=FilmRequest(key:a,mode:.hold)
      slow.request(req);slow.present(slow.next)
      slow.observe(FilmPosition(request:req,frame:f))
      slow.request(FilmRequest(key:featured,mode:.once))
      var fast=slow,steps=0
      while fast.leaving {
        let end=fast.segmentEnd()-1
        require(end>=fast.shown!.frame && end<clip.frames,"segment bounds")
        fast.observe(FilmPosition(request:req,frame:end))
        while slow.shown!.frame<end {
          let step=slow.next
          require(step.frame==slow.shown!.frame+1,"skipped an earlier exit")
          slow.present(step)
        }
        require(slow.next==fast.next,"segment disagrees with reference")
        slow.present(slow.next);fast.present(fast.next);steps+=1
        require(steps<=clip.frames,"interrupt loop")
      }
      require(fast.shown?.request.key==featured && fast.shown?.frame==0,"missing handoff")
    }
    for b in library.clips.keys {
      for f in [0,clip.frames/5,clip.frames/2,clip.frames*4/5,clip.frames-1] {
        var t=FilmTimeline(clips:library.clips,idle:idle)
        t.request(FilmRequest(key:a,mode:.once))
        for _ in 0...f {t.present(t.next)}
        t.request(FilmRequest(key:idle,mode:.once))
        t.request(FilmRequest(key:b,mode:.once))
        var previous=f,remaining=0
        while t.leaving {
          let next=t.next
          if next.frame==0 {
            require(next.request.key==b && previous==clip.frames-1,"handoff "+a+" → "+b)
          } else {
            require(next.request.key==a && (next.frame==previous+1 || clip.film!.exits?.contains([previous,next.frame])==true),"unapproved cut")
          }
          previous=next.frame;t.present(next);remaining+=1
          require(remaining<=clip.frames,"stuck")
        }
        maxFrames=max(maxFrames,remaining);checks+=1
      }
    }
  }
  print("ordered interruptions",checks,"sustains",loops,"longest exit in frames",maxFrames)
}

func readEveryFrame() throws {
  var count=0
  for key in library.clips.keys.sorted() {
    let s=library.clips[key]!
    for start in [0]+(s.film?.exits?.map{$0[1]} ?? [])+(s.film?.sustain.map{[$0[0]]} ?? []) {
      let reader=FilmReader(key:key,url:root.appendingPathComponent(s.file),frame:start,count:s.frames)
      for i in start..<(start==0 ? s.frames : start+1) {
        let until=Date(timeIntervalSinceNow:5)
        var frame:FilmFrame?
        while frame==nil && Date()<until {
          frame=try reader.take()
          if frame==nil { Thread.sleep(forTimeInterval:0.001) }
        }
        guard let frame else {fatalError("missing frame "+key)}
        require(!frame.hit(0,0) && !frame.hit(0.999,0.999),"opaque borders \(key) \(i)")
        require(frame.pixels.contains(255),"empty frame");count+=1
      }
      reader.cancel()
    }
  }
  print("decoded including seeks",count)
}

func windowTest() {
  let app=NSApplication.shared
  app.setActivationPolicy(.accessory)
  let view=Sprite(frame:NSRect(x:0,y:0,width:192,height:208))
  let window=NSPanel(contentRect:view.frame,styleMask:[.borderless,.nonactivatingPanel],backing:.buffered,defer:false)
  window.isOpaque=false;window.backgroundColor = .clear;window.level = .floating
  window.contentView=view;window.setFrameOrigin(CGPoint(x:80,y:100))
  window.orderFrontRegardless()
  require(view.load(roleID),"load")
  guard let film=view.film else {fatalError("no movie library")}
  // Both surfaces must use the movie's neutral entry during decoder startup.
  for copy in [false,true] {
    let layer=CALayer()
    film.draw(layer,bounds:view.bounds,copy:copy)
    require(layer.contents != nil,"movie entry available before decode")
    require(layer.frame==FilmPlayer.rect(view.bounds),"entry and movie share registration")
    require(film.hit(CGPoint(x:96,y:96),in:view.bounds) &&
            !film.hit(CGPoint(x:1,y:1),in:view.bounds),"transparent entry hit map")
  }
  film.setVisible(true)
  let target=FilmRequest(key:featured,mode:.once)
  film.request(target)
  let start=ProcessInfo.processInfo.systemUptime
  var samples=[Double](),last = -1
  while ProcessInfo.processInfo.systemUptime-start < 18 {
    autoreleasepool {
      run(0.004)
      if let pos=film.pose,pos.request==target,pos.frame != last {
        require(pos.frame==last+1,"missing frame \(pos.frame) after \(last)")
        last=pos.frame;samples.append(ProcessInfo.processInfo.systemUptime-start)
        require(view.clipLayer.sublayers?.contains(where:{$0.opacity==1})==true,"layer empty")
      }
    }
    if last>0 && film.pose?.request==film.time.idle {break}
  }
  print("window",samples.count,"first",samples.first ?? -1,"last",samples.last ?? -1)
  require(samples.count==library.clips[featured]!.frames,"incomplete featured")
  require(film.pose?.request==film.time.idle,"return to idle")
  print("visible",window.isVisible,window.occlusionState.rawValue,"frame",film.pose?.frame ?? -1,"active",film.active,"bounds",view.bounds)
  require(film.hit(CGPoint(x:96,y:112),in:view.bounds),"body hit")
  require(!film.hit(CGPoint(x:3,y:202),in:view.bounds),"corner click-through")
  let gaps=zip(samples.dropFirst(),samples).map(-).sorted()
  print("frame interval median",gaps[gaps.count/2],"p95",gaps[gaps.count*95/100],"max",gaps.last!)
  film.setVisible(false)
  let before=film.pose
  run(0.35)
  require(!film.active && film.pose==before,"hidden player paused")
  film.setVisible(true);run(0.4)
  require(film.active && film.pose != before,"resume")
  window.orderOut(nil);film.setVisible(false)
}

func benchmark() {
  let app=NSApplication.shared
  app.setActivationPolicy(.accessory)
  let view=Sprite(frame:NSRect(x:0,y:0,width:134,height:145))
  let window=NSPanel(contentRect:view.frame,styleMask:[.borderless,.nonactivatingPanel],backing:.buffered,defer:false)
  window.isOpaque=false;window.backgroundColor = .clear;window.level = .floating
  window.contentView=view;window.setFrameOrigin(CGPoint(x:80,y:100))
  window.orderFrontRegardless()
  require(view.load(roleID),"load")
  view.film!.setVisible(true)
  run(3)
  func userTime()->Double {
    var r=rusage();getrusage(RUSAGE_SELF,&r)
    return Double(r.ru_utime.tv_sec+r.ru_stime.tv_sec)+Double(r.ru_utime.tv_usec+r.ru_stime.tv_usec)/1000000
  }
  let start=userTime()
  for _ in 1...6 {autoreleasepool{run(5)}}
  print("movie CPU percent",(userTime()-start)/30*100,"active",view.film!.active,"frame",view.film!.pose?.frame ?? -1)
  view.film!.setVisible(false);window.orderOut(nil)
}
switch args[1] {
case "record":recordHandoff(URL(fileURLWithPath:args[2]))
case "record-gaze":recordHandoff(URL(fileURLWithPath:args[2]),scene:.gaze)
case "record-work":recordHandoff(URL(fileURLWithPath:args[2]),scene:.work)
case "record-sleep":recordHandoff(URL(fileURLWithPath:args[2]),scene:.sleep)
case "travel":try travelCheck(URL(fileURLWithPath:args[2]))
case "host":try hostCheck(URL(fileURLWithPath:args[2]))
case "benchmark":benchmark()
case "joins":auditJoins()
case "decode":try readEveryFrame()
case "window":windowTest()
default:exit(2)
}
