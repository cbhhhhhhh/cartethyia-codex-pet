// Codex Pet Plus · a little sound wave with two wings and a guiding star.
// swift scripts/mac-icon.swift <output.iconset> && iconutil -c icns <output.iconset>
import AppKit
let destination=URL(fileURLWithPath:CommandLine.arguments[1])
try FileManager.default.createDirectory(at:destination,withIntermediateDirectories:true)
func color(_ n:Int,_ alpha:Double=1)->NSColor {
  NSColor(srgbRed:CGFloat(n>>16)/255,green:CGFloat((n>>8)&255)/255,blue:CGFloat(n&255)/255,alpha:alpha)
}
func shape(_ points:[(Int,Int)])->NSBezierPath {
  func p(_ i:Int)->NSPoint { .init(x:points[i].0,y:points[i].1) }
  let path=NSBezierPath()
  path.move(to:p(0))
  for i in stride(from:1,to:points.count,by:3) {path.curve(to:p(i+2),controlPoint1:p(i),controlPoint2:p(i+1))}
  path.close();return path
}
func star(_ x:Int,_ y:Int,_ r:Int) -> NSBezierPath {
  let a=r/6
  return shape([(x,y+r),(x+a,y+a),(x+a,y+a),(x+r,y),(x+a,y-a),(x+a,y-a),(x,y-r),(x-a,y-a),(x-a,y-a),(x-r,y),(x-a,y+a),(x-a,y+a),(x,y+r)])
}
func fill(_ path:NSBezierPath,_ t:Int,_ b:Int,shadow:Bool=false){
  NSGraphicsContext.saveGraphicsState()
  if shadow {
    let shade=NSShadow();shade.shadowColor=color(0x14243B,0.25)
    shade.shadowBlurRadius=15;shade.shadowOffset=NSSize(width:0,height:-8);shade.set()
    color(b).setFill();path.fill()
    NSGraphicsContext.restoreGraphicsState()
    NSGraphicsContext.saveGraphicsState()
  }
  NSGradient(starting:color(t),ending:color(b))!.draw(in:path,angle:270)
  NSGraphicsContext.restoreGraphicsState()
}
func paint(){
  let tile=NSBezierPath(roundedRect:.init(x:100,y:100,width:824,height:824),xRadius:190,yRadius:190)
  fill(tile,0x25617C,0x182348,shadow:true)
  NSGraphicsContext.saveGraphicsState()
  tile.addClip()
  let glow=NSGradient(starting:color(0x75EEE0,0.9),ending:color(0x24D6D2,0))!
  glow.draw(fromCenter:.init(x:180,y:1000),radius:0,toCenter:.init(x:180,y:1000),radius:846,options:[])
  let ambient=NSGradient(starting:color(0x9177F2,0.75),ending:color(0x6F5BD9,0))!
  ambient.draw(fromCenter:.init(x:908,y:102),radius:0,toCenter:.init(x:908,y:102),radius:700,options:[])
  NSGraphicsContext.restoreGraphicsState()
  tile.lineWidth=5;color(0xFFFFFF,0.34).setStroke();tile.stroke()
  // Continuous silhouette at small sizes. Both sides share the exact same cubic splines.
  for reflected in [false,true] {
    NSGraphicsContext.saveGraphicsState()
    if reflected {
      let t=NSAffineTransform();t.translateX(by:1024,yBy:0);t.scaleX(by:-1,yBy:1);t.concat()
    }
    let lower=shape([(431,472),(381,528),(239,441),(272,330),(302,233),(437,292),(431,472)])
    fill(lower,0x4DECCD,0x9CEBFD,shadow:true)
    let wing=shape([(430,534),(424,656),(180,802),(202,651),(219,539),(240,475),(356,443),(399,428),(433,456),(430,534)])
    fill(wing,0xFFFFFF,0xBDF6FF,shadow:true)
    let reflection=shape([(226,683),(289,689),(396,606),(415,548),(383,642),(233,751),(226,683)])
    color(0xFFFFFF,0.9).setFill();reflection.fill()
    NSGraphicsContext.restoreGraphicsState()
  }
  let body=NSBezierPath(roundedRect:.init(x:471,y:345,width:82,height:245),xRadius:41,yRadius:41)
  fill(body,0xFFFFFF,0xFFF3D6,shadow:true)
  fill(star(512,706,108),0xFFFCE9,0xFFCB68,shadow:true)
  fill(star(757,785,40),0xFFFFFF,0xFFEFC0)
}
for points in [16,32,128,256,512] {
  for factor in [1,2] {
    let n=points*factor
    let rep=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:n,pixelsHigh:n,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
    NSGraphicsContext.saveGraphicsState()
    let g=NSGraphicsContext(bitmapImageRep:rep)!
    NSGraphicsContext.current=g
    g.cgContext.scaleBy(x:CGFloat(n)/1024,y:CGFloat(n)/1024)
    paint()
    NSGraphicsContext.restoreGraphicsState()
    let file="icon_\(points)x\(points)"+(factor==2 ? "@2x":"")+".png"
    try rep.representation(using:.png,properties:[:])!.write(to:destination.appendingPathComponent(file))
  }
}
