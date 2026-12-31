import AppKit
import SwiftUI

struct Mark: View {
  var body: some View {
    Canvas { c, size in
      let k = size.width / 100
      c.scaleBy(x: k, y: k)
      c.fill(
        Path(roundedRect: CGRect(x: 0, y: 0, width: 100, height: 100), cornerRadius: 24),
        with: .color(Color(red: 0.085, green: 0.105, blue: 0.11)))
      var a = Path()
      a.addLines([
        CGPoint(x: 13, y: 78), CGPoint(x: 42, y: 21), CGPoint(x: 58, y: 21), CGPoint(x: 87, y: 78),
        CGPoint(x: 69, y: 78), CGPoint(x: 50, y: 40), CGPoint(x: 31, y: 78),
      ])
      a.closeSubpath()
      c.fill(a, with: .color(.white))
      c.fill(
        Path(ellipseIn: CGRect(x: 42, y: 62, width: 16, height: 16)),
        with: .color(Color(red: 0.76, green: 0.98, blue: 0.32)))
    }.aspectRatio(1, contentMode: .fit)
  }
}

struct ReplyView: View {
  let turn: Exchange
  let running: Bool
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
        Mark().frame(width: 23, height: 23)
        Text(verbatim: turn.assistant).font(.headline)
        Spacer()
        if !turn.answer.isEmpty {
          Button {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(turn.answer, forType: .string)
          } label: {
            Image(systemName: "doc.on.doc")
          }
          .buttonStyle(.plain).foregroundStyle(.secondary).help("Copy answer")
        }
      }
      if running && turn.answer.isEmpty {
        HStack {
          ProgressView().controlSize(.small)
          Text("Waiting for local model…").foregroundStyle(.secondary)
        }
      } else {
        Text(formatted(turn.answer)).textSelection(.enabled).lineSpacing(5).fixedSize(
          horizontal: false, vertical: true)
      }
      if !turn.notice.isEmpty { Text(turn.notice).font(.callout).foregroundStyle(.secondary) }
      if !turn.sources.isEmpty {
        DisclosureGroup("Sources (\(turn.sources.count))") {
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
          Button("Done") { source = nil }.keyboardShortcut(.cancelAction)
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

struct Workspace: View {
  @ObservedObject var app: Controller
  @FocusState private var focused: Bool
  @LocalState private var columns: NavigationSplitViewVisibility = .all
  private let models = ["qwen3.5:27b", "qwen3.5:9b"]
  private func modelLabel(_ name: String) -> String {
    name == models[0] ? "Qwen 3.5 · 27B" : "Qwen 3.5 · 9B"
  }

  var sidebar: some View {
    VStack(alignment: .leading, spacing: 18) {
      HStack(spacing: 10) {
        Mark().frame(width: 32, height: 32)
        Text(app.assistantName).font(.system(size: 23, weight: .semibold)).tracking(-0.8)
          .lineLimit(1).minimumScaleFactor(0.65).help(app.assistantName)
      }
      Picker("Scope", selection: Binding(get: { app.scope }, set: { app.setScope($0) })) {
        Text("Personal").tag("personal")
        Text("Work").tag("work")
      }.labelsHidden().pickerStyle(.segmented)
      Button {
        app.newChat()
        focused = true
      } label: {
        Label("New chat", systemImage: "square.and.pencil").frame(
          maxWidth: .infinity, alignment: .leading)
      }.keyboardShortcut("n").controlSize(.large)
      Button {
        app.memoryVisible = true
      } label: {
        Label("Memory", systemImage: "brain.head.profile").padding(.horizontal, 8)
      }.buttonStyle(.plain).keyboardShortcut("m", modifiers: [.command, .shift])
      Divider()
      Text("Documents").font(.headline).foregroundStyle(.secondary)
      Button {
        app.chooseFolder()
      } label: {
        Label(app.folder?.lastPathComponent ?? "Choose folder…", systemImage: "folder")
          .lineLimit(1).truncationMode(.middle)
      }.keyboardShortcut("o").help(app.folder?.path ?? "Choose a folder")
      if app.folder != nil {
        Toggle("Include subfolders", isOn: $app.recursive)
        Toggle("Semantic search", isOn: $app.semantic)
        Button("Disconnect folder") {
          app.shutdown()
          app.folder = nil
          app.research = false
        }
        .buttonStyle(.link)
        Text("Read-only access. New chat refreshes the folder.").font(.caption).foregroundStyle(
          .secondary)
      } else {
        Text("Select a folder to ask about local files.").font(.callout).foregroundStyle(.secondary)
      }
      Spacer()
      Label("Local Ollama", systemImage: "desktopcomputer").font(.callout).foregroundStyle(
        .secondary)
    }
    .padding(18).frame(maxWidth: .infinity, alignment: .leading)
    .navigationSplitViewColumnWidth(min: 205, ideal: 232, max: 300).disabled(app.busy)
  }

  var welcome: some View {
    VStack(spacing: 16) {
      Spacer()
      Mark().frame(width: 62, height: 62)
      Text(app.research ? "What should I look for?" : "What’s on your mind?")
        .font(.system(size: 30, weight: .semibold)).tracking(-0.8)
      Text(
        app.research
          ? "Search in " + (app.folder?.lastPathComponent ?? "a folder")
          : "Chat stays on this Mac. Save what matters in Memory."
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
            ReplyView(turn: turn, running: app.busy && app.messages.last?.id == turn.id)
          }
          Color.clear.frame(height: 1).id("bottom")
        }.frame(maxWidth: 740).padding(24).frame(maxWidth: .infinity)
      }.onChange(of: app.messages.last?.answer) { _, _ in reader.scrollTo("bottom", anchor: .bottom)
      }
    }
  }

  var composer: some View {
    VStack(alignment: .leading, spacing: 10) {
      if let error = app.error {
        Text(verbatim: error).foregroundStyle(.red).font(.callout).textSelection(.enabled)
      }
      VStack(alignment: .leading, spacing: 12) {
        TextField(
          app.research ? "Ask about these documents…" : "Message your assistant…", text: $app.draft,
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
              app.research ? "Documents" : "Chat",
              systemImage: app.research ? "doc.text.magnifyingglass" : "bubble.left")
          }.buttonStyle(.bordered).disabled(app.busy)
            .help("Switch between conversation and folder research")
          Spacer()
          if app.draft.utf8.count > 900 {
            Text("\(app.draft.utf8.count)/1000 bytes").font(.caption)
              .foregroundStyle(app.draft.utf8.count > 1000 ? Color.red : Color.secondary)
          }
          if app.busy {
            Button {
              app.stop()
            } label: {
              Image(systemName: "stop.circle.fill").font(.system(size: 30))
            }
            .buttonStyle(.plain).keyboardShortcut(.escape, modifiers: []).help("Stop response")
          } else {
            Button {
              app.ask()
            } label: {
              Image(systemName: "arrow.up.circle.fill").font(.system(size: 30))
            }
            .buttonStyle(.plain).keyboardShortcut(.return, modifiers: .command).help("Send")
            .disabled(
              app.draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                || app.draft.utf8.count > 1000)
          }
        }
      }
      .padding(15).background(.background, in: RoundedRectangle(cornerRadius: 20))
      .overlay(RoundedRectangle(cornerRadius: 20).stroke(.primary.opacity(0.15)))
      .shadow(color: .black.opacity(0.05), radius: 6, y: 2)
      Text("Return to send   ·   Shift-Return for a new line   ·   Esc to stop")
        .font(.caption).foregroundStyle(.secondary).frame(maxWidth: .infinity)
    }.frame(maxWidth: 740).padding(.horizontal, 24).padding(.bottom, 16)
  }

  var body: some View {
    NavigationSplitView(columnVisibility: $columns) {
      sidebar
    } detail: {
      VStack(spacing: 0) {
        if app.messages.isEmpty { welcome } else { transcript }
        composer
      }
      .toolbar {
        ToolbarItem(placement: .principal) {
          Picker("Model", selection: $app.model) {
            ForEach(models, id: \.self) { m in Text(modelLabel(m)).tag(m) }
          }.labelsHidden().pickerStyle(.menu).fixedSize().disabled(app.busy)
        }
      }
    }
    .onAppear { app.refreshIdentity() }
    .navigationTitle("Lemma").frame(minWidth: 820, minHeight: 560)
    .sheet(isPresented: $app.memoryVisible) { MemoryView(app: app) }
    .onAppear { focused = true }
    .onDisappear { app.shutdown() }
  }
}

@main
struct LemmaApp: App {
  @StateObject private var controller = Controller()
  var body: some Scene {
    Window("Lemma", id: "main") { Workspace(app: controller) }
      .defaultSize(width: 1080, height: 730)
      .windowToolbarStyle(.unified)
  }
}

// Use the SwiftUI property wrapper across SDK versions.
typealias LocalState<Value> = SwiftUI.State<Value>
