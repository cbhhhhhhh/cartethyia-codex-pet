import Foundation

// All ranges are zero based, with an exclusive upper bound. The frames of
// each movie already contain the complete drawing, including its props.
// A join names a pair of matching poses chosen during production. A request
// can leave early only at one of these joins, or at the neutral last frame.
struct FilmCut: Decodable {
  let id, master, native, mask: String
  let sustain: [Int]?
  let restFrames: [Int]?
  let exits: [[Int]]?
  let travelFrames: [Int]?
  let gazeIndex: Int?
  // Optional measured matches between neighboring directions. Each row
  // gives the outgoing frame, destination sector and incoming frame.
  let gazeJoins: [[Int]]?
  let facesRight: Bool?
  let opposite: String?
  // Choreographed ground distance, in thousandths of the configured pet height.
  // Piecewise interpolation follows the support foot through changes of pace.
  let stride: [[Int]]?
  var travelLength: Double {Double(stride?.last?.last ?? 660)/1000}
  func distance(at frame:Int) -> Double {
    guard let points=stride,let last=points.last,last.count==2,last[1]>0 else {
      guard let range=travelFrames,range.count==2 else{return 0}
      let t=max(0,min(1,Double(frame-range[0])/Double(max(1,range[1]-range[0]-1))))
      return t*t*(3-2*t)
    }
    if frame>=last[0] {return 1}
    for (a,b) in zip(points,points.dropFirst()) where a.count==2 && b.count==2 {
      guard a[0]<=frame && frame<b[0] else {continue}
      let t=Double(frame-a[0])/Double(b[0]-a[0])
      return (Double(a[1])+t*Double(b[1]-a[1]))/Double(last[1])
    }
    return 0
  }
}
struct FilmRequest: Equatable {
  enum Mode { case once, hold, preview }
  let key: String
  let mode: Mode
  var flipped = false
}
struct FilmPosition: Equatable {
  let request: FilmRequest
  let frame: Int
}
struct FilmTimeline {
  let clips: [String:ClipSpec]
  let idle: FilmRequest
  private(set) var wanted: FilmRequest
  private(set) var shown: FilmPosition?
  // Monotonically identifies a performance, including two requests for
  // the same one-shot while the first performance is still playing.
  private(set) var generation = 0
  private(set) var playingGeneration = -1

  init(clips: [String:ClipSpec], idle: String) {
    self.clips=clips
    self.idle=FilmRequest(key:idle, mode:.hold)
    wanted=self.idle
  }
  mutating func request(_ target: FilmRequest) {
    guard clips[target.key]?.film != nil else { return }
    if wanted == target && target.mode != .once { return }
    generation += 1
    wanted=target
    // A transient request that never got on screen can be withdrawn.
    if shown?.request == target && target.mode == .hold { playingGeneration=generation }
  }
  var leaving: Bool { shown != nil && generation != playingGeneration }
  var rate: Double {
    guard leaving else {return 1}
    // A glance is short. Finish its recorded return promptly when the
    // pointer moves, without speeding up the actual held expression.
    if let key=shown?.request.key,clips[key]?.film?.gazeIndex != nil {return 2.0}
    return 1.20
  }
  // Allow a few more original frames if they lead straight into a nearby
  // glance. Otherwise use the normal return to the empty-handed pose.
  private func glanceJoin(_ now:FilmPosition, _ cut:FilmCut) -> [Int]? {
    guard leaving, now.request.mode == .hold, wanted.mode == .hold,
          let source=cut.gazeIndex, let target=clips[wanted.key],
          let direction=target.film?.gazeIndex, let matches=cut.gazeJoins,
          [1,15].contains(abs(source-direction)) else {return nil}
    let nextExit=cut.exits?.first(where:{$0[0]>=now.frame})?[0] ?? (clips[now.request.key]?.frames ?? 0)
    return matches.first { row in
      row.count==3 && row[0]>=now.frame && row[0]<=nextExit+4 && row[0]<(clips[now.request.key]?.frames ?? 0) &&
      row[1]==direction && row[2]>0 && row[2]<target.frames
    }
  }
  var next: FilmPosition {
    let start=FilmPosition(request:wanted,frame:0)
    guard let now=shown, let clip=clips[now.request.key], let cut=clip.film else { return start }
    let f=now.frame+1
    if leaving {
      if let match=glanceJoin(now,cut) {
        if match[0]==now.frame {return FilmPosition(request:wanted,frame:match[2])}
        return FilmPosition(request:now.request,frame:f)
      }
      if let pair=cut.exits?.first(where:{$0.count==2 && $0[0]==now.frame && $0[1]>now.frame && $0[1]<clip.frames}) {
        return FilmPosition(request:now.request,frame:pair[1])
      }
    } else if now.request.mode == .hold, let span=cut.sustain,span.count==2,f==span[1] {
      return FilmPosition(request:now.request,frame:span[0])
    }
    if f < clip.frames { return FilmPosition(request:now.request,frame:f) }
    if !leaving && now.request.mode == .once { return FilmPosition(request:idle,frame:0) }
    return start
  }
  // The clock advances only after the decoder has delivered the next frame.
  // A late read keeps the last image on screen, including at a loop boundary.
  mutating func present(_ pos:FilmPosition) {
    if pos.frame==0 || (pos.request==wanted && pos.request != shown?.request) {
      if !leaving && shown?.request.mode == .once && pos.request == idle {
        generation += 1; wanted=idle
      }
      playingGeneration=generation
    }
    shown=pos
  }
  mutating func observe(_ pos:FilmPosition) {shown=pos}
  // Locate the last consecutive drawing before a loop, exit or clip change.
  // The hardware clock can run the entire interval without per-frame timers.
  func segmentEnd() -> Int {
    guard let now=shown,let clip=clips[now.request.key] else{return 0}
    if leaving {
      if let cut=clip.film, let match=glanceJoin(now,cut), match[0]<clip.frames {
        return match[0]+1
      }
      return min(clip.frames,(clip.film?.exits?.filter{$0[0]>=now.frame}.map{$0[0]}.min() ?? (clip.frames-1))+1)
    }
    if now.request.mode == .hold,let range=clip.film?.sustain,now.frame<range[1] {return range[1]}
    return clip.frames
  }
  mutating func resumeAtRequestedEntry() { shown=nil;playingGeneration = -1 }
}
