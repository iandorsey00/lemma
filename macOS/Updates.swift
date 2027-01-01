import SwiftUI
import AppKit

@MainActor
final class Updates: ObservableObject {
  @Published var showing = false
  @Published var webTag: String?
  @Published var webStatus = ""
  @Published var available: String?
  var hasWeb: Bool {
    FileManager.default.fileExists(atPath: FileManager.default.homeDirectoryForCurrentUser
      .appendingPathComponent("Library/Application Support/Lemma/Remote/app/VERSION").path)
  }
  func web(_ tag: String? = nil) {
    guard !checking && !installing else { return }
    checking = true
    webTag = nil
    webStatus = tr("Checking web release…", "正在检查网页版本…")
    Task {
      defer { checking = false }
      let result = await Self.run(tag.map { ["install",$0] } ?? ["check"], script:"web_release.py")
      guard let result else {
        webStatus = tr("Web update failed. Check GitHub, signing key and build tools.", "网页更新失败，请检查网络、签名和构建工具。")
        return
      }
      if tag != nil {
        webStatus = tr("Installed. Reload Safari after the service restarts.", "已安装。服务重启后请刷新 Safari。")
      } else {
        webTag = result.isEmpty ? nil : result
        webStatus = webTag == nil ? tr("Web is current.", "网页已是最新版本。") : result
      }
    }
  }
  @Published var checking = false
  @Published var installing = false
  @Published var status = tr("No check this session.", "本次尚未检查更新。")
  let current = "v" + (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0.0.0")
  var hasKey: Bool { Bundle.main.url(forResource: "release", withExtension: "pub") != nil }

  func automaticCheck() {
    let defaults = UserDefaults.standard
    guard defaults.bool(forKey: "dailyUpdates"),
      Date().timeIntervalSince1970 - defaults.double(forKey: "lastUpdateCheck") >= 86400 else { return }
    check()
  }

  func check() {
    guard !checking && !installing else { return }
    UserDefaults.standard.set(Date().timeIntervalSince1970, forKey: "lastUpdateCheck")
    checking = true
    status = tr("Checking GitHub…", "正在检查 GitHub…")
    Task {
      defer { checking = false }
      guard let tag = await Self.run(["check"]), tag.hasPrefix("v") else {
        status = tr("Couldn’t check GitHub. Try again later.", "无法连接 GitHub，请稍后重试。")
        return
      }
      available = tag == current ? nil : tag
      status = available == nil ? tr("No newer release found.", "已是最新版本。") : tr("Release \(tag) is available. Signature checked during installation.", "有新版本 \(tag)，安装时将验证签名。")
    }
  }

  func install() {
    guard let tag = available, !installing && !checking && hasKey else { return }
    installing = true
    status = tr("Verifying, building and testing \(tag)… Keep Lemma open.", "正在验证、构建并测试 \(tag)… 请保持 Lemma 打开。")
    Task {
      guard await Self.run(["install",tag]) != nil else {
        status = tr("Install failed. Check the release signature, network and Xcode tools.", "安装失败。请检查版本签名、网络和 Xcode 工具。")
        installing = false
        return
      }
      let launch = Process()
      launch.executableURL = URL(fileURLWithPath: "/usr/bin/open")
      launch.arguments = ["-n", Bundle.main.bundlePath]
      try? launch.run()
      NSApplication.shared.terminate(nil)
    }
  }

  static func run(_ arguments: [String], script: String = "updater.py", input: Data? = nil) async -> String? {
    guard let resources = Bundle.main.resourceURL else { return nil }
    return await Task.detached {
      do {
        let exe = try String(contentsOf: resources.appendingPathComponent("python-path"), encoding: .utf8)
        let proc = Process(), pipe = Pipe()
        proc.executableURL = URL(fileURLWithPath: exe.trimmingCharacters(in: .whitespacesAndNewlines))
        proc.arguments = ["-IB", resources.appendingPathComponent(script).path] + arguments
        proc.standardOutput = pipe
        proc.standardError = FileHandle.nullDevice
        let stdin = Pipe()
        if input != nil { proc.standardInput = stdin }
        try proc.run()
        if let input {
          try stdin.fileHandleForWriting.write(contentsOf: input)
          try stdin.fileHandleForWriting.close()
        }
        let data = pipe.fileHandleForReading.readDataToEndOfFile()
        proc.waitUntilExit()
        guard proc.terminationStatus == 0 else { return nil }
        return String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
      } catch { return nil }
    }.value
  }
}

struct UpdateSheet: View {
  @ObservedObject var updates: Updates
  @AppStorage("dailyUpdates") private var daily = false
  @LocalState private var confirm = false
  @LocalState private var webConfirm = false
  var body: some View {
    VStack(alignment: .leading, spacing: 16) {
      if updates.hasWeb {
        HStack {
          Button(tr("Check web updates", "检查网页更新")) { updates.web() }
          if let tag = updates.webTag {
            Button(tr("Update web ", "更新网页 ") + tag) { webConfirm = true }
              .alert(tr("Install signed update and restart web chat?", "安装签名版本并重启网页聊天？"), isPresented:$webConfirm) {
                Button(tr("Install", "安装")) { updates.web(tag) }
                Button(tr("Cancel", "取消"),role:.cancel) {}
              }
          }
        }.disabled(updates.checking)
        Text(updates.webStatus).font(.caption)
        Divider()
      }
      Text("Lemma " + updates.current).font(.title2.bold())
      Toggle(tr("Check for updates daily while Lemma is open", "运行 Lemma 时每天检查更新"), isOn: $daily)
        .onChange(of: daily) { _, enabled in if enabled { updates.automaticCheck() } }
      Text(tr("Checks contact GitHub for public version tags. Chats, memories and documents stay on this Mac.", "检查更新时会访问 GitHub 获取公开版本号。聊天、记忆和文档都保留在这台 Mac 上。"))
        .font(.callout).foregroundStyle(.secondary)
      Text(updates.status).fixedSize(horizontal: false, vertical: true)
      if !updates.hasKey { Text(tr("Installation requires a trusted release key.", "安装需要可信的发布密钥。")).foregroundStyle(.secondary) }
      HStack {
        Button(tr("Check Now", "立即检查")) { updates.check() }.disabled(updates.checking)
        if let tag = updates.available {
          Link(tr("Review", "查看"), destination: URL(string: "https://github.com/iandorsey00/lemma/releases/tag/" + tag)!)
          Button(tr("Install ", "安装 ") + tag) { confirm = true }.disabled(updates.checking || !updates.hasKey)
        }
        Spacer()
        Button(tr("Done", "完成")) { updates.showing = false }.keyboardShortcut(.cancelAction)
      }
    }.padding(24).frame(width: 475).disabled(updates.installing)
    .interactiveDismissDisabled(updates.installing)
    .alert(tr("Install and restart Lemma?", "要安装更新并重启 Lemma 吗？"), isPresented: $confirm) {
      Button(tr("Cancel", "取消"), role: .cancel) {}
      Button(tr("Install and Restart", "安装并重启")) { updates.install() }
    } message: {
      Text(tr("The current chat and any unsent draft will close. Your saved memories and settings stay in place. A backup of the app will be kept.", "当前对话和未发送的草稿将关闭。已保存的记忆和设置会保留，并将备份应用。"))
    }
  }
}
