import CoreGraphics
import Foundation
import ImageIO

func section(_ type: String, _ content: Data) -> Data {
  var length = UInt32(content.count + 8).bigEndian
  return Data(type.utf8) + withUnsafeBytes(of: &length) { Data($0) } + content
}
let codes = [
  16: ["icp4", "ic11"], 32: ["icp5", "ic12"], 128: ["ic07", "ic13"], 256: ["ic08", "ic14"],
  512: ["ic09", "ic10"],
]
var payload = Data()
for size in [16, 32, 128, 256, 512] {
  for scale in [1, 2] {
    let n = size * scale
    let ctx = CGContext(
      data: nil, width: n, height: n, bitsPerComponent: 8, bytesPerRow: 0,
      space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    let side = CGFloat(n) * 0.824
    let offset = (CGFloat(n) - side) / 2
    let rect = CGRect(x:offset,y:offset,width:side,height:side)
    ctx.addPath(CGPath(roundedRect:rect,cornerWidth:side*0.225,cornerHeight:side*0.225,transform:nil))
    ctx.clip()
    ctx.translateBy(x:offset,y:offset)
    ctx.scaleBy(x:side/100,y:side/100)
    let colors = [CGColor(red:0.06, green:0.04, blue:0.54, alpha:1),
                  CGColor(red:0.26, green:0.23, blue:0.99, alpha:1)] as CFArray
    let sky = CGGradient(colorsSpace:CGColorSpaceCreateDeviceRGB(),colors:colors,locations:nil)!
    ctx.drawLinearGradient(sky,start:.zero,end:CGPoint(x:80,y:100),options:.drawsAfterEndLocation)
    // Rounded vertical stroke and foot with a folded corner.
    ctx.setFillColor(gray:1,alpha:1)
    ctx.move(to:CGPoint(x:23,y:18))
    ctx.addLine(to:CGPoint(x:23,y:65))
    ctx.addQuadCurve(to:CGPoint(x:41,y:83),control:CGPoint(x:23,y:83))
    ctx.addLine(to:CGPoint(x:45,y:83))
    ctx.addLine(to:CGPoint(x:45,y:39))
    ctx.addLine(to:CGPoint(x:77,y:39))
    ctx.addQuadCurve(to:CGPoint(x:56,y:18),control:CGPoint(x:77,y:18))
    ctx.closePath()
    ctx.fillPath()
    ctx.setFillColor(red:0.26,green:1,blue:0.74,alpha:1)
    ctx.move(to:CGPoint(x:23,y:18))
    ctx.addLine(to:CGPoint(x:61,y:18))
    ctx.addQuadCurve(to:CGPoint(x:83,y:48),control:CGPoint(x:83,y:18))
    ctx.addCurve(to:CGPoint(x:23,y:18),control1:CGPoint(x:62,y:46),control2:CGPoint(x:68,y:23))
    ctx.fillPath()
    let buffer = NSMutableData()
    let dest = CGImageDestinationCreateWithData(buffer, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, ctx.makeImage()!, nil)
    precondition(CGImageDestinationFinalize(dest))
    payload += section(codes[size]![scale - 1], buffer as Data)
  }
}
try section("icns", payload).write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
