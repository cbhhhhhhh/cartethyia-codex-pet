import AppKit

// Use the real floating panel and wall/floor integration. Never synthesize
// global mouse or keyboard input. Keep all profile writes in the test home.
func travelCheck(_ destination:URL) throws {
  let app=NSApplication.shared
  app.setActivationPolicy(.accessory)
  let h=Host(),w=h.overlay
  let area=NSScreen.main!.visibleFrame
  h.s.config.select(roleID)
  h.s.config.placement="desktop";h.s.config.lockScreen=true
  h.s.config.muted=true;h.s.config.randomActions=false;h.s.config.snap=false
  w.contentView=h.sprite;h.sprite.host=h
  w.isOpaque=false;w.backgroundColor = .clear;w.ignoresMouseEvents=true
  w.setFrame(CGRect(x:area.midX-60,y:area.midY,width:130,height:130),display:true)
  w.orderFrontRegardless()
  require(h.sprite.load(roleID),"load for travel")
  let player=h.sprite.film!
  player.setVisible(true)
  var results=[String:Double]()
  func id()->String {player.pose.flatMap{library.clips[$0.request.key]?.film?.id} ?? ""}
  func key(_ id:String)->String {library.clips.first{$0.value.film?.id==id}!.key}
  func until(_ label:String,_ seconds:Double=26,_ test:()->Bool) {
    let start=Date()
    while !test() {
      require(-start.timeIntervalSinceNow<seconds,label+" timed out during "+id())
      run(0.01)
    }
  }
  until("idle"){id()=="idle" && player.hasFrame}
  let mid=CGPoint(x:area.midX-60,y:area.midY)
  h.place(mid);h.settle();run(0.35)
  require(abs(w.frame.minY-mid.y)<1,"parked in midair")
  for (name,expected,sign) in [("walk","walk",1.0),("walk","walkleft",-1.0),(chaseID,chaseID+"left",-1.0),("runleft","run",1.0)] {
    h.place(CGPoint(x:sign>0 ? area.minX+4 : area.maxX-w.frame.width-4,y:mid.y))
    let origin=w.frame.minX
    require(h.performClip(key(name),speak:false),"request travel")
    until("chosen direction "+expected){id()==expected && h.flight != nil}
    require(player.pose?.request.flipped==false,"unmirrored first frame")
    var last=origin,delta=0.0
    until("finish "+expected) {
      let x=w.frame.minX
      require(x>=area.minX-1 && w.frame.maxX<=area.maxX+1,"travel bounds")
      require((x-last)*sign >= -1,"backward window during stride")
      delta=max(delta,abs(x-last));last=x
      return h.flight==nil && id()=="idle"
    }
    let actual=(w.frame.minX-origin)*sign
    let planned=library.clips[key(expected)]!.film!.travelLength*w.frame.height/1.044
    let available=sign>0 ? area.maxX-origin-w.frame.width : origin-area.minX
    require(abs(actual-min(planned,available))<=2 && delta<45,"stride distance "+expected)
    results[expected+"DistancePt"]=actual;results[expected+"MaxStepPt"]=delta
  }
  h.place(CGPoint(x:area.maxX-180,y:mid.y))
  h.dragPose()
  until("suspension"){id()=="held" && (player.pose?.frame ?? 0)>=17}
  h.fling(CGVector(dx:1650,dy:115))
  var right=false,left=false,floor=false,bounced=false,previous=w.frame.origin
  until("fling",32) {
    let f=w.frame
    require(f.minX>=area.minX-1 && f.maxX<=area.maxX+1 && f.minY>=area.minY-1 && f.maxY<=area.maxY+1,"fling bounds")
    if f.minX>previous.x {right=true}
    if right && f.minX<previous.x {left=true}
    if f.minY<area.minY+2 {floor=true}
    if floor && f.minY>area.minY+8 {bounced=true}
    previous=f.origin
    return h.flight==nil
  }
  require(right && left && bounced && abs(w.frame.minY-area.minY)<2,"wall and floor bounce")
  until("return to rest"){id()=="idle" && h.sprite.activeClip==nil}
  results["wallReversal"]=1;results["floorBounce"]=1;results["midairParking"]=1
  w.orderOut(nil);h.timers(false)
  try JSONSerialization.data(withJSONObject:results,options:[.prettyPrinted,.sortedKeys]).write(to:destination)
  print("native travel",results.count)
}
