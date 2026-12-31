import AppKit
import SwiftUI

enum Wallpaper {
  static let image: NSImage? = {
    let file = FileManager.default.homeDirectoryForCurrentUser
      .appendingPathComponent(".config/local-intelligence/wallpaper.jpg")
    guard let info = try? FileManager.default.attributesOfItem(atPath: file.path),
          info[.type] as? FileAttributeType == .typeRegular,
          info[.ownerAccountID] as? UInt32 == getuid(),
          let mode = info[.posixPermissions] as? Int, mode & 0o077 == 0,
          let size = info[.size] as? Int, size < 4000000 else { return nil }
    return NSImage(contentsOf: file)
  }()
}

struct PersonalBackdrop: View {
  var image: NSImage
  var reading: Bool
  var body: some View {
    GeometryReader { proxy in
      Image(nsImage: image)
        .resizable().scaledToFill()
        .frame(width: proxy.size.width, height: proxy.size.height)
        .clipped()
        .overlay(Color(nsColor: .windowBackgroundColor).opacity(reading ? 0.87 : 0))
    }.allowsHitTesting(false).accessibilityHidden(true)
  }
}
