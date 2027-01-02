import AppKit
import SwiftUI

struct Passage: Decodable, Identifiable {
  let id: Int
  let source, text: String
}

struct Fact: Decodable, Identifiable {
  let id, text, kind, source: String
  let docs: Bool
}

struct Event: Decodable {
  let assistant, delta, answer, error, notice, choice: String?
  let sources: [Passage]?
  let memories: [Fact]?
  let revision: Int?
}

struct Exchange: Identifiable {
  let id = UUID()
  let question: String
  var assistant = "Assistant"
  var answer = ""
  var notice = ""
  var sources: [Passage] = []
}

@MainActor
final class Controller: ObservableObject {
  @Published private(set) var assistantName = "Assistant"
  @Published var scope = "personal"
  @Published var model = "quality"
  @Published var defaultModel = "quality" {
    didSet {
      UserDefaults.standard.set(defaultModel, forKey: "defaultChatMode")
      if messages.isEmpty && !busy { model = defaultModel }
    }
  }
  @Published var folder: URL?
  @Published var recursive = false
  @Published var semantic = true
  @Published var personalContext = false
  @Published var research = false
  @Published var messages: [Exchange] = []
  @Published var facts: [Fact] = []
  @Published var busy = false
  @Published var writing = false
  @Published var draft = ""
  @Published var error: String?
  @Published var memoryVisible = false
  private var worker: Process?
  private var input: FileHandle?
  private var generation = UUID()
  private var waitingAnswer = false
  var onSaved: (() -> Void)?

  private let resources: URL
  init(resources: URL = Bundle.main.resourceURL!) {
    self.resources = resources
    if let mode = UserDefaults.standard.string(forKey: "defaultChatMode"),
       ["automatic", "fast", "quality"].contains(mode) {
      defaultModel = mode
      model = mode
    }
  }

  private func launch() throws {
    if worker?.isRunning == true { return }
    let path = try String(
      contentsOf: resources.appendingPathComponent("python-path"), encoding: .utf8
    )
    .trimmingCharacters(in: .whitespacesAndNewlines)
    let child = Process()
    child.executableURL = URL(fileURLWithPath: path)
    child.arguments = ["-IBu", resources.appendingPathComponent("desktop.py").path]
    child.currentDirectoryURL = resources
    let pipe = Pipe()
    let result = Pipe()
    child.standardInput = pipe
    child.standardOutput = result
    child.standardError = FileHandle.nullDevice
    try child.run()
    worker = child
    input = pipe.fileHandleForWriting
    generation = UUID()
    let tag = generation
    let output = result.fileHandleForReading
    Task { [weak self] in
      do {
        for try await line in output.bytes.lines {
          guard let self, self.generation == tag else { return }
          let event = try JSONDecoder().decode(Event.self, from: Data(line.utf8))
          self.receive(event)
        }
        if let self, self.generation == tag {
          self.fail(tr("The local controller closed. Try again or rebuild with Python 3.10+.", "本地控制程序已退出。请重试或使用 Python 3.10 及以上版本重新构建。"))
        }
      } catch {
        if let self, self.generation == tag { self.fail(error.localizedDescription) }
      }
    }
  }

  func shutdown() {
    generation = UUID()
    try? input?.close()
    if let p = worker, p.isRunning { p.terminate() }
    worker = nil
    input = nil
    busy = false
    writing = false
    waitingAnswer = false
    onSaved = nil
  }

  private func fail(_ reason: String) {
    if waitingAnswer, let turn = messages.last {
      draft = turn.question
      messages.removeLast()
    }
    shutdown()
    error = reason
  }

  private func receive(_ event: Event) {
    if let name = event.assistant {
      assistantName = name
      if !waitingAnswer && event.answer == nil && event.delta == nil {
        busy = false
        return
      }
    }
    if waitingAnswer, let name = event.assistant, !messages.isEmpty {
      messages[messages.count - 1].assistant = name
    }
    if let reason = event.error {
      if waitingAnswer, let turn = messages.last {
        draft = turn.question
        messages.removeLast()
      }
      waitingAnswer = false
      busy = false
      writing = false
      onSaved = nil
      error = reason
    } else if let part = event.delta, waitingAnswer {
      messages[messages.count - 1].answer += part
    } else if let answer = event.answer, waitingAnswer {
      let i = messages.count - 1
      messages[i].answer = answer
      messages[i].sources = event.sources ?? []
      messages[i].notice = [event.choice.map { modeName($0) }, event.notice]
        .compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
      waitingAnswer = false
      busy = false
    } else if let records = event.memories {
      facts = records
      memoryRevision = event.revision
      writing = false
      busy = false
      let callback = onSaved
      onSaved = nil
      callback?()
    }
  }

  private func submit(_ body: [String: Any]) {
    guard !busy else { return }
    busy = true
    error = nil
    do {
      try launch()
      var request = body
      request["scope"] = scope
      var bytes = try JSONSerialization.data(withJSONObject: request)
      bytes.append(10)
      guard let input else { throw CocoaError(.fileWriteUnknown) }
      try input.write(contentsOf: bytes)
    } catch { fail(error.localizedDescription) }
  }

  func ask() {
    let question = draft.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !busy, !question.isEmpty, question.utf8.count <= 1000 else { return }
    var body: [String: Any] = ["action": "ask", "model": model, "text": question]
    body["personalContext"] = personalContext
    if research {
      guard let folder else {
        chooseFolder()
        return
      }
      body["folder"] = folder.path
      body["recursive"] = recursive
      body["semantic"] = semantic
    }
    draft = ""
    messages.append(Exchange(question: question, assistant: assistantName))
    waitingAnswer = true
    submit(body)
  }

  func stop() {
    guard waitingAnswer else { return }
    shutdown()
    messages[messages.count - 1].answer = ""
    messages[messages.count - 1].sources = []
    messages[messages.count - 1].notice = tr("Stopped. Conversation context reset.", "已停止，对话上下文已重置。")
  }

  func newChat() {
    guard !writing else { return }
    shutdown()
    personalContext = false
    model = defaultModel
    messages = []
    facts = []
    draft = ""
    error = nil
  }

  func refreshIdentity() {
    submit(["action": "identity"])
  }

  func setScope(_ value: String) {
    guard scope != value, !busy else { return }
    newChat()
    folder = nil
    recursive = false
    research = false
    scope = value
    assistantName = "Assistant"
    refreshIdentity()
  }

  func chooseFolder() {
    let panel = NSOpenPanel()
    panel.canChooseFiles = false
    panel.canChooseDirectories = true
    panel.allowsMultipleSelection = false
    panel.prompt = tr("Choose folder", "选择文件夹")
    panel.message = tr("Lemma will read supported documents when you ask in Documents mode.", "在文档模式下提问时，Lemma 会读取支持的文档。")
    if panel.runModal() == .OK, let url = panel.url {
      shutdown()
      folder = url
      recursive = false
      research = true
      error = nil
    }
  }

  private var memoryRevision: Int?
  func deleteMemories() {
    guard !busy, let revision = memoryRevision else { return }
    writing = true
    onSaved = { [weak self] in self?.newChat() }
    submit(["action":"deleteMemories", "confirm":scope, "revision":revision])
  }

  func memories() {
    facts = []
    submit(["action": "memories"])
  }

  func update(
    _ action: String, id: String, text: String = "", kind: String = "fact",
    docs: Bool = false, completed: @escaping () -> Void
  ) {
    guard !busy else { return }
    writing = true
    onSaved = completed
    submit(["action": action, "key": id, "text": text, "kind": kind, "docs": docs])
  }
}

func modeName(_ mode: String) -> String {
  switch mode {
  case "automatic": return tr("Automatic", "自动")
  case "fast": return tr("Fast", "快速")
  default: return tr("Quality", "高质量")
  }
}
