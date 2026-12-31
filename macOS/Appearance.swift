import Foundation

enum Appearance {
  // Read only display preferences. Identity validation lives in the controller.
  private static let settings: [String: Any] = {
    let root = FileManager.default.homeDirectoryForCurrentUser
      .appendingPathComponent(".config/local-intelligence")
    let folder = root.appendingPathComponent("settings")
    let file = folder.appendingPathComponent("personal.json")
    for url in [root, folder, file] {
      guard let a = try? FileManager.default.attributesOfItem(atPath: url.path),
            a[.type] as? FileAttributeType == (url == file ? .typeRegular : .typeDirectory),
            a[.ownerAccountID] as? UInt32 == getuid(),
            let mode = a[.posixPermissions] as? Int, mode & 0o077 == 0 else { return [:] }
    }
    guard let size = try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize, size <= 1024,
          let data = try? Data(contentsOf:file),
          let fields = try? JSONSerialization.jsonObject(with:data) as? [String:Any] else { return [:] }
    return fields
  }()
  static let chinese = settings["language"] as? String == "zh-Hans"
  static let showMark = settings["showMark"] as? Bool == true
}

func tr(_ english: String, _ chinese: String) -> String {
  Appearance.chinese ? chinese : english
}

import SwiftUI
import AppKit
import ImageIO

struct InstanceMark: View {
  let size: CGFloat
  private static let custom = loadLogo(
    FileManager.default.homeDirectoryForCurrentUser
      .appendingPathComponent(".config/local-intelligence/settings/logo.png"),
    enabled: Appearance.showMark)

  static func loadLogo(_ file: URL, enabled: Bool) -> NSImage? {
    guard enabled else { return nil }
    guard let a = try? FileManager.default.attributesOfItem(atPath: file.path),
          a[.type] as? FileAttributeType == .typeRegular,
          a[.ownerAccountID] as? UInt32 == getuid(),
          a[.referenceCount] as? Int == 1,
          let mode = a[.posixPermissions] as? Int, mode & 0o077 == 0,
          let count = a[.size] as? Int, count <= 1048576,
          let bytes = try? Data(contentsOf: file), bytes.count <= 1048576,
          let src = CGImageSourceCreateWithData(bytes as CFData, nil),
          CGImageSourceGetType(src) as String? == "public.png",
          let attrs = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString:Any],
          let w = attrs[kCGImagePropertyPixelWidth] as? Int, (1...1024).contains(w),
          let h = attrs[kCGImagePropertyPixelHeight] as? Int, (1...1024).contains(h),
          let bitmap = CGImageSourceCreateImageAtIndex(src, 0, nil) else { return nil }
    return NSImage(cgImage:bitmap, size:.zero)
  }

  // The plugin belongs to the running account. A scope change never changes the Dock tile.
  static func dockImage(_ logo: NSImage?) -> NSImage? {
    guard let bitmap = logo?.cgImage(forProposedRect:nil, context:nil, hints:nil),
          let canvas = CGContext(data:nil, width:1024, height:1024, bitsPerComponent:8,
            bytesPerRow:0, space:CGColorSpaceCreateDeviceRGB(),
            bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
    let tile = CGRect(x:90, y:90, width:844, height:844)
    canvas.addPath(CGPath(roundedRect:tile, cornerWidth:190, cornerHeight:190, transform:nil))
    canvas.clip()
    canvas.interpolationQuality = .high
    let scale = tile.width / CGFloat(max(bitmap.width, bitmap.height))
    let w = CGFloat(bitmap.width) * scale, h = CGFloat(bitmap.height) * scale
    canvas.draw(bitmap, in:CGRect(x:512-w/2, y:512-h/2, width:w, height:h))
    guard let icon = canvas.makeImage() else { return nil }
    return NSImage(cgImage:icon, size:NSSize(width:512,height:512))
  }

  @MainActor static func applyDockIcon() {
    NSApplication.shared.applicationIconImage = dockImage(custom)
  }

  var body: some View {
    if Appearance.showMark {
      Image(nsImage: Self.custom ?? NSApp.applicationIconImage)
        .resizable().scaledToFit().frame(width:size,height:size)
        .clipShape(RoundedRectangle(cornerRadius:size * 0.25, style:.continuous))
        .accessibilityHidden(true)
    }
  }
}
