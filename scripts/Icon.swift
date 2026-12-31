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
    ctx.translateBy(x: 0, y: CGFloat(n))
    ctx.scaleBy(x: CGFloat(n) / 120, y: -CGFloat(n) / 120)
    ctx.translateBy(x: 10, y: 10)
    ctx.addPath(
      CGPath(
        roundedRect: CGRect(x: 0, y: 0, width: 100, height: 100), cornerWidth: 23, cornerHeight: 23,
        transform: nil))
    ctx.setFillColor(red: 0.085, green: 0.105, blue: 0.11, alpha: 1)
    ctx.fillPath()
    ctx.setFillColor(gray: 1, alpha: 1)
    ctx.addLines(between: [
      CGPoint(x: 13, y: 78), CGPoint(x: 42, y: 21), CGPoint(x: 58, y: 21), CGPoint(x: 87, y: 78),
      CGPoint(x: 69, y: 78), CGPoint(x: 50, y: 40), CGPoint(x: 31, y: 78),
    ])
    ctx.fillPath()
    ctx.setFillColor(red: 0.76, green: 0.98, blue: 0.32, alpha: 1)
    ctx.fillEllipse(in: CGRect(x: 42, y: 62, width: 16, height: 16))
    let buffer = NSMutableData()
    let dest = CGImageDestinationCreateWithData(buffer, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, ctx.makeImage()!, nil)
    precondition(CGImageDestinationFinalize(dest))
    payload += section(codes[size]![scale - 1], buffer as Data)
  }
}
try section("icns", payload).write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
