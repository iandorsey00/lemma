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
