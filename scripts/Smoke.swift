import Foundation
import AppKit

@main struct Smoke {
  @MainActor static func wait(_ app: Controller) async throws {
    for _ in 0..<1200 {
      if !app.busy {
        if let error = app.error {
          print(error)
          exit(1)
        }
        return
      }
      try await Task.sleep(nanoseconds: 100_000_000)
    }
    print("No response from desktop controller")
    exit(1)
  }
  @MainActor static func main() async throws {
    let root = URL(fileURLWithPath: CommandLine.arguments[1])
    let home = URL(fileURLWithPath: ProcessInfo.processInfo.environment["HOME"]!)
    guard home.lastPathComponent.hasPrefix("local-intelligence-test.") else { exit(1) }
    let logo = home.appendingPathComponent("test-logo.png")
    precondition(InstanceMark.dockImage(nil) == nil)
    precondition(InstanceMark.loadLogo(logo, enabled:true) == nil)
    let fixture = NSImage(contentsOf: root.appendingPathComponent("Lemma.icns"))!
    let png = NSBitmapImageRep(data:fixture.tiffRepresentation!)!.representation(using:.png,properties:[:])!
    try png.write(to:logo)
    try FileManager.default.setAttributes([.posixPermissions:0o600],ofItemAtPath:logo.path)
    precondition(InstanceMark.loadLogo(logo, enabled:false) == nil)
    let tile = InstanceMark.dockImage(InstanceMark.loadLogo(logo,enabled:true))
    precondition(tile?.size.width == 512)
    try FileManager.default.setAttributes([.posixPermissions:0o644],ofItemAtPath:logo.path)
    precondition(InstanceMark.loadLogo(logo, enabled:true) == nil)
    print("Dock artwork and fallback passed.")
    let app = Controller(resources: root)
    defer { app.shutdown() }
    precondition(app.model == "quality")
    app.model = "fast"
    app.newChat()
    precondition(app.model == "quality")
    app.update("add", id: "", text: "Cobalt", kind: "preference", docs: false) {}
    try await wait(app)
    precondition(app.facts.first?.text == "Cobalt")
    app.update("correct", id: "1", text: "Indigo") {}
    try await wait(app)
    precondition(app.facts.first?.text == "Indigo")
    app.setScope("work")
    try await wait(app)
    app.memories()
    try await wait(app)
    precondition(app.facts.isEmpty)
    app.setScope("personal")
    try await wait(app)
    app.update("forget", id: "1") {}
    try await wait(app)
    precondition(app.facts.isEmpty)
    app.update("add", id: "", text: "Erase me") {}
    try await wait(app)
    app.draft = "Discard draft"
    app.deleteMemories()
    try await wait(app)
    precondition(app.facts.isEmpty && app.draft.isEmpty)
    app.memories()
    try await wait(app)
    precondition(app.facts.isEmpty)
    print("Native controller and isolated memory passed.")
    do {
      let settings = home.appendingPathComponent(".config/local-intelligence/settings")
      try FileManager.default.createDirectory(at: settings, withIntermediateDirectories: true,
        attributes: [.posixPermissions: 0o700])
      let config = settings.appendingPathComponent("personal.json")
      try #"{"name":"River"}"#.write(to: config, atomically: true, encoding: .utf8)
      try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: config.path)
      app.refreshIdentity()
      try await wait(app)
      precondition(app.assistantName == "River")
      app.setScope("work")
      try await wait(app)
      precondition(app.assistantName == "Assistant")
      app.setScope("personal")
      try await wait(app)
      precondition(app.assistantName == "River")
      print("Account name and scope switching passed.")
    }
    if CommandLine.arguments.contains("--live") {
      let docs = home.appendingPathComponent("Sample")
      try FileManager.default.createDirectory(at: docs, withIntermediateDirectories: true)
      try "The test marker is BLUE-614.".write(
        to: docs.appendingPathComponent("test.md"), atomically: true, encoding: .utf8)
      app.folder = docs
      app.research = true
      app.draft = "Read test.md. Give the marker and its citation."
      app.ask()
      try await wait(app)
      guard let result = app.messages.first, result.assistant == "River", result.answer.contains("BLUE-614"),
        result.sources.first?.text.contains("BLUE-614") == true
      else {
        print("Live check did not return the test marker and source.")
        exit(1)
      }
      print("Native 27B document reply and source passed.")
    }
  }
}
