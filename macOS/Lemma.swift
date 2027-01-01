import AppKit
import SwiftUI

struct ReplyView: View {
  let turn: Exchange
  let running: Bool
  let personal: Bool
  @LocalState private var source: Passage?
  var body: some View {
    VStack(alignment: .leading, spacing: 14) {
      HStack {
        Spacer(minLength: 48)
        Text(verbatim: turn.question).textSelection(.enabled)
          .padding(.horizontal, 16).padding(.vertical, 11)
          .background(.quaternary.opacity(0.65), in: RoundedRectangle(cornerRadius: 17))
      }
      HStack {
        if personal { InstanceMark(size: 23) }
        Text(verbatim: turn.assistant).font(.headline)
        Spacer()
        if !turn.answer.isEmpty {
          Button {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(turn.answer, forType: .string)
          } label: {
            Image(systemName: "doc.on.doc")
          }
          .buttonStyle(.plain).foregroundStyle(.secondary).help(tr("Copy answer", "复制回答"))
        }
      }
      if running && turn.answer.isEmpty {
        HStack {
          ProgressView().controlSize(.small)
          Text(tr("Waiting for or loading local model…", "正在等待或加载本地模型…")).foregroundStyle(.secondary)
        }
      } else {
        Text(formatted(turn.answer)).textSelection(.enabled).lineSpacing(5).fixedSize(
          horizontal: false, vertical: true)
      }
      if !turn.notice.isEmpty { Text(turn.notice).font(.callout).foregroundStyle(.secondary) }
      if !turn.sources.isEmpty {
        DisclosureGroup(tr("Sources (\(turn.sources.count))", "来源（\(turn.sources.count)）")) {
          ForEach(turn.sources) { item in
            Button("[\(item.id)]  " + item.source) { source = item }
              .buttonStyle(.link).frame(maxWidth: .infinity, alignment: .leading).padding(
                .vertical, 3)
          }
        }.font(.callout)
      }
    }
    .sheet(item: $source) { item in
      VStack(alignment: .leading, spacing: 16) {
        HStack {
          Text(item.source).font(.headline)
          Spacer()
          Button(tr("Done", "完成")) { source = nil }.keyboardShortcut(.cancelAction)
        }
        ScrollView {
          Text(verbatim: item.text).textSelection(.enabled).lineSpacing(4).frame(
            maxWidth: .infinity, alignment: .leading)
        }
      }.padding(24).frame(width: 540, height: 360)
    }
  }

  func formatted(_ value: String) -> AttributedString {
    if running { return AttributedString(value) }
    var result =
      (try? AttributedString(
        markdown: value, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace)))
      ?? AttributedString(value)
    result.link = nil
    return result
  }
}

struct ModelPicker: View {
  @Binding var selection: String
  var body: some View {
    Picker(tr("Model", "模型"), selection: $selection) {
      ForEach(["quality", "fast", "automatic"], id: \.self) { mode in
        Text(modeName(mode)).tag(mode)
      }
    }.labelsHidden().pickerStyle(.menu).fixedSize()
      .help(tr("Quality for precision, Fast for short questions, Automatic chooses locally.",
               "高质量适合精确任务，快速适合简短问题，自动模式在本地选择。"))
  }
}

struct Workspace: View {
  @ObservedObject var app: Controller
  @ObservedObject var updates: Updates
  @FocusState private var focused: Bool
  @LocalState private var columns: NavigationSplitViewVisibility = .all
  private var knowledge: URL {
    FileManager.default.homeDirectoryForCurrentUser
      .appendingPathComponent(".config/local-intelligence/knowledge", isDirectory: true)
  }

  @LocalState private var savedVisible = false
  @LocalState private var remoteVisible = false
  @LocalState private var deletingChat = false
  var sidebar: some View {
    VStack(alignment: .leading, spacing: 13) {
      HStack(spacing: 10) {
        if app.scope == "personal" { InstanceMark(size: 32) }
        Text(app.assistantName).font(.system(size: 23, weight: .semibold)).tracking(-0.8)
          .lineLimit(1).minimumScaleFactor(0.65).help(app.assistantName)
      }
      Picker(tr("Scope", "使用场景"), selection: Binding(get: { app.scope }, set: { app.setScope($0) })) {
        Text(tr("Personal", "个人")).tag("personal")
        Text(tr("Work", "工作")).tag("work")
      }.labelsHidden().pickerStyle(.segmented)
      Button {
        app.newChat()
        focused = true
      } label: {
        Label(tr("New chat", "新对话"), systemImage: "square.and.pencil").frame(
          maxWidth: .infinity, alignment: .leading)
      }.keyboardShortcut("n").controlSize(.large)
      Button { savedVisible = true } label: {
        Label(tr("Saved chats", "已保存的对话"), systemImage: "bubble.left.and.bubble.right")
      }.keyboardShortcut("f").buttonStyle(.plain)
      Toggle(tr("Use memories and profile", "使用记忆和个人资料"), isOn: $app.personalContext)
        .toggleStyle(.checkbox).font(.callout)
      if !app.messages.isEmpty || !app.draft.isEmpty {
        Button(role: .destructive) { deletingChat = true } label: {
          Label(tr("Delete chat", "删除对话"), systemImage: "trash")
        }.alert(tr("Delete this chat and draft?", "删除本次对话和草稿？"), isPresented: $deletingChat) {
          Button(tr("Delete", "删除"), role: .destructive) { app.newChat() }
          Button(tr("Cancel", "取消"), role: .cancel) {}
        } message: { Text(tr("Saved memories stay in place.", "已保存的记忆将保留。")) }
      }
      Button {
        app.memoryVisible = true
      } label: {
        Label(tr("Memory", "记忆"), systemImage: "brain.head.profile").padding(.horizontal, 8)
      }.buttonStyle(.plain).keyboardShortcut("m", modifiers: [.command, .shift])
      if app.scope == "personal", FileManager.default.fileExists(atPath: knowledge.path) {
        Button {
          app.shutdown()
          app.folder = knowledge
          app.recursive = false
          app.research = true
          app.error = nil
          focused = true
        } label: {
          Label(tr("My knowledge", "我的知识库"), systemImage: "books.vertical").padding(.horizontal, 8)
        }.buttonStyle(.plain).help(tr("Use your private notes in Documents mode", "在文档模式下使用私人笔记"))
      }
      Divider()
      Text(tr("Documents", "文档")).font(.headline).foregroundStyle(.secondary)
      Button {
        app.chooseFolder()
      } label: {
        Label(app.folder?.lastPathComponent ?? tr("Choose folder…", "选择文件夹…"), systemImage: "folder")
          .lineLimit(1).truncationMode(.middle)
      }.keyboardShortcut("o").help(app.folder?.path ?? tr("Choose a folder", "选择文件夹"))
      if app.folder != nil {
        Toggle(tr("Include subfolders", "包含子文件夹"), isOn: $app.recursive)
        Toggle(tr("Semantic search", "语义搜索"), isOn: $app.semantic)
        Button(tr("Disconnect folder", "断开文件夹连接")) {
          app.shutdown()
          app.folder = nil
          app.research = false
        }
        .buttonStyle(.link)
        Text(tr("Read-only access. New chat refreshes the folder.", "仅可读取。新建对话时会刷新文件夹。")).font(.caption).foregroundStyle(
          .secondary)
      } else {
        Text(tr("Select a folder to ask about local files.", "选择文件夹后，就可以针对本地文件提问。")).font(.callout).foregroundStyle(.secondary)
      }
      Spacer()
      if app.scope == "personal" {
        Button { remoteVisible = true } label: {
          Label(tr("Remote access…", "远程访问…"), systemImage: "iphone.gen3")
        }.buttonStyle(.link)
      }
      Button { updates.showing = true } label: {
        Label(updates.available.map { tr("Update to ", "更新至 ") + $0 } ?? tr("Updates…", "更新…"), systemImage: "arrow.down.circle")
      }.buttonStyle(.link)
      HStack(spacing: 6) {
        Text(tr("Local Ollama", "本地 Ollama"))
        Spacer()
        Link(destination: URL(string: "https://github.com/iandorsey00/lemma")!) {
          HStack(spacing: 3) {
            Text("Lemma")
            Image(systemName: "arrow.up.right").font(.system(size: 9))
          }
        }.buttonStyle(.plain).help(tr("View Lemma on GitHub", "在 GitHub 上查看 Lemma"))
      }.font(.caption).foregroundStyle(.secondary)
    }
    .padding(18).frame(maxWidth: .infinity, alignment: .leading)
    .navigationSplitViewColumnWidth(min: 205, ideal: 232, max: 300).disabled(app.busy)
  }

  var wallpaper: NSImage? { app.scope == "personal" ? Wallpaper.image : nil }

  var welcome: some View {
    VStack(spacing: 16) {
      Spacer()
      if app.scope == "personal" { InstanceMark(size: 62) }
      Text(app.research ? tr("What should I look for?", "想查找什么？") : tr("What’s on your mind?", "想聊点什么？"))
        .font(.system(size: 30, weight: .semibold)).tracking(-0.8)
      Text(
        app.research
          ? tr("Search in ", "搜索范围：") + (app.folder?.lastPathComponent ?? tr("a folder", "文件夹"))
          : tr("Chat stays on this Mac. Save what matters in Memory.", "对话保留在这台 Mac 上。重要的内容可以保存到记忆中。")
      )
      .foregroundStyle(.secondary).multilineTextAlignment(.center)
      Spacer()
    }.frame(maxWidth: .infinity)
  }

  var transcript: some View {
    ScrollViewReader { reader in
      ScrollView {
        VStack(alignment: .leading, spacing: 30) {
          ForEach(app.messages) { turn in
            ReplyView(turn: turn, running: app.busy && app.messages.last?.id == turn.id, personal: app.scope == "personal")
          }
          Color.clear.frame(height: 1).id("bottom")
        }.frame(maxWidth: 740).padding(24).frame(maxWidth: .infinity)
      }.onChange(of: app.messages.last?.answer) { _, _ in reader.scrollTo("bottom", anchor: .bottom)
      }
    }
  }

  var composer: some View {
    VStack(alignment: .leading, spacing: 10) {
      Text(tr("Temporary · Not saved", "临时对话 · 不保存")).font(.callout).foregroundStyle(.secondary)
      if let error = app.error {
        Text(verbatim: error).foregroundStyle(.red).font(.callout).textSelection(.enabled)
      }
      VStack(alignment: .leading, spacing: 12) {
        TextField(
          app.research ? tr("Ask about these documents…", "针对这些文档提问…") : tr("Message your assistant…", "想聊点什么？"), text: $app.draft,
          axis: .vertical
        )
        .textFieldStyle(.plain).font(.system(size: 16)).lineLimit(1...7)
        .focused($focused).onSubmit { app.ask() }
        .onKeyPress(keys: [.return], phases: .down) { press in
          if press.modifiers.contains(.shift) { return .ignored }
          app.ask()
          return .handled
        }
        HStack {
          Button {
            if app.folder == nil { app.chooseFolder() } else { app.research.toggle() }
            focused = true
          } label: {
            Label(
              app.research ? tr("Documents", "文档") : tr("Chat", "聊天"),
              systemImage: app.research ? "doc.text.magnifyingglass" : "bubble.left")
          }.buttonStyle(.bordered).disabled(app.busy)
            .help(tr("Switch between conversation and folder research", "切换聊天和文档模式"))
          Spacer()
          if app.draft.utf8.count > 900 {
            Text(tr("\(app.draft.utf8.count)/1000 bytes", "\(app.draft.utf8.count)/1000 字节")).font(.caption)
              .foregroundStyle(app.draft.utf8.count > 1000 ? Color.red : Color.secondary)
          }
          if app.busy {
            Button {
              app.stop()
            } label: {
              Image(systemName: "stop.circle.fill").font(.system(size: 30))
            }
            .buttonStyle(.plain).keyboardShortcut(.escape, modifiers: []).help(tr("Stop response", "停止回答"))
          } else {
            Button {
              app.ask()
            } label: {
              Image(systemName: "arrow.up.circle.fill").font(.system(size: 30))
            }
            .buttonStyle(.plain).keyboardShortcut(.return, modifiers: .command).help(tr("Send", "发送"))
            .disabled(
              app.draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                || app.draft.utf8.count > 1000)
          }
        }
      }
      .padding(15).background(.background, in: RoundedRectangle(cornerRadius: 20))
      .overlay(RoundedRectangle(cornerRadius: 20).stroke(.primary.opacity(0.15)))
      .shadow(color: .black.opacity(0.05), radius: 6, y: 2)
      Text(tr("Return to send   ·   Shift-Return for a new line   ·   Esc to stop", "回车发送   ·   Shift + 回车换行   ·   Esc 停止"))
        .font(.caption).foregroundStyle(.secondary)
        .padding(.horizontal, 9).padding(.vertical, 4)
        .background(.regularMaterial, in: Capsule()).frame(maxWidth: .infinity)
    }.frame(maxWidth: 740).padding(.horizontal, 24).padding(.bottom, 16)
  }

  var body: some View {
    NavigationSplitView(columnVisibility: $columns) {
      ScrollView { sidebar }
        .navigationSplitViewColumnWidth(min: 220, ideal: 248, max: 310)
    } detail: {
      VStack(spacing: 0) {
        if app.messages.isEmpty && wallpaper != nil && !app.research {
          Spacer()
        } else if app.messages.isEmpty { welcome } else { transcript }
        composer
      }
      .background {
        if let image = wallpaper {
          PersonalBackdrop(image: image, reading: !app.messages.isEmpty || app.research)
        }
      }
      .toolbar {
        ToolbarItem(placement: .principal) {
          ModelPicker(selection: $app.model).disabled(app.busy)

        }
      }
    }
    .onAppear {
      InstanceMark.applyDockIcon()
      app.refreshIdentity()
    }
    .navigationTitle(app.assistantName).frame(minWidth: 820, minHeight: 560)
    .sheet(isPresented: $app.memoryVisible) { MemoryView(app: app) }
    .sheet(isPresented: $savedVisible) {
      SavedChats(scope: app.scope, name: app.assistantName, model: app.defaultModel)
    }
    .sheet(isPresented: $remoteVisible) { RemoteAccessSheet() }
    .sheet(isPresented: $updates.showing) { UpdateSheet(updates: updates) }
    .task {
      while !Task.isCancelled {
        updates.automaticCheck()
        do { try await Task.sleep(for: .seconds(1800)) } catch { return }
      }
    }
    .onAppear { focused = true }
    .onDisappear { app.shutdown() }
  }
}

@main
struct LemmaApp: App {
  @StateObject private var updates = Updates()
  @StateObject private var controller = Controller()
  var body: some Scene {
    Window(Text(verbatim: controller.assistantName), id: "main") { Workspace(app: controller, updates: updates) }
      .defaultSize(width: 1080, height: 730)
      .windowToolbarStyle(.unified)
      .commands {
        CommandGroup(replacing: .appInfo) {
          Button(tr("About Lemma and licenses…","关于 Lemma 与许可…")) {
            let notices = ["LICENSE", "THIRD_PARTY_NOTICES.md"].map { file -> String in
              guard let url = Bundle.main.resourceURL?.appendingPathComponent(file),
                    let text = try? String(contentsOf: url, encoding: .utf8) else { return file }
              return text
            }.joined(separator: "\n")
            NSApp.orderFrontStandardAboutPanel(options: [
              .credits: NSAttributedString(string: notices, attributes: [
                .font: NSFont.systemFont(ofSize: 12), .foregroundColor: NSColor.labelColor
              ])
            ])
          }
        }
        CommandGroup(after: .appInfo) {
          Button(tr("Check for Updates…", "检查更新…")) { updates.showing = true; updates.check() }
            .disabled(controller.busy || controller.memoryVisible || updates.installing)
        }
      }
    Settings {
      VStack(alignment: .leading, spacing: 12) {
        Text(tr("Default for new chats", "新对话默认模型")).font(.headline)
        ModelPicker(selection: $controller.defaultModel)
        Text(tr("Quality favors precision and translation. Fast favors short replies. Automatic considers the task and available local models.",
                "高质量适合精确任务与翻译。快速适合简短回答。自动模式根据任务和可用的本地模型选择。"))
          .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
      }.padding(24).frame(width: 360)
    }
  }
}

// Use the SwiftUI property wrapper across SDK versions.
typealias LocalState<Value> = SwiftUI.State<Value>
