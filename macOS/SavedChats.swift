import AppKit
import SwiftUI
import UniformTypeIdentifiers

private struct SavedTurn: Decodable, Identifiable {
  let id, question, answer, status: String
  let model: String?
  let seq, superseded: Int
  let created: Double
  let refs: [String]

  var label: String {
    switch status {
    case "unavailable": return tr("Model unavailable · Check Ollama or switch modes", "模型不可用 · 请检查 Ollama 或切换模式")
    case "translation_failed": return tr("Translation check failed · Shorten the source or try Quality", "翻译检查失败 · 请缩短原文或尝试高质量")
    case "incomplete": return tr("Translation may omit text · Select Quality and retry", "译文可能有遗漏 · 请选择高质量后重试")
    case "polarity": return tr("Negation may have changed · Select Quality and retry", "否定含义可能有误 · 请选择高质量后重试")
    case "preservation": return tr("Protected text or layout changed · Select Quality and retry", "受保护的文字或格式有变化 · 请选择高质量后重试")
    case "format_failed": return tr("Output language or format check failed · Select Quality and retry", "输出语言或格式检查失败 · 请选择高质量后重试")
    case "context_limit": return tr("Context too large · Shorten the source", "上下文过长 · 请缩短原文")
    case "busy": return tr("Local model busy · Retry shortly", "本地模型正忙 · 请稍后重试")
    case "generating" where answer.isEmpty: return tr("Waiting or loading…", "等待或加载中…")
    case "generating": return tr("Generating…", "生成中…")
    case "stopped": return tr("Stopped", "已停止")
    case "interrupted": return tr("Interrupted", "已中断")
    case "failed": return tr("Failed · Check Ollama", "失败 · 请检查 Ollama")
    default: return superseded == 1 ? tr("Earlier answer", "先前的回答") : tr("Completed", "已完成")
    }
  }
}

private struct SavedInfo: Decodable, Identifiable {
  let id, title, source, preference: String
  let rev, pinned, archived: Int
  let updated: Double
  let match: Int?
  let preview: String?
  let unavailable: Bool?
  let turns: [SavedTurn]?
  let more: Bool?
  var display: String { title.isEmpty ? tr("New chat", "新对话") : title }
}

private struct HistoryReply: Decodable {
  let id, text, error: String?
  let items: [SavedInfo]?
  let more: Bool?
}

private func sourceName(_ mode: String) -> String {
  switch mode {
  case "profile": return tr("Profile", "个人资料")
  case "documents": return tr("Approved documents", "已批准的文档")
  case "notes": return tr("Reference notes", "参考笔记")
  case "memories": return tr("Confirmed memories", "已确认的记忆")
  case "inferred": return tr("Unconfirmed inferences", "未经确认的推测")
  default: return tr("No sources", "不读取资料")
  }
}

struct SavedChats: View {
  let scope, name, model: String
  @Environment(\.dismiss) private var dismiss
  @LocalState private var rows: [SavedInfo] = []
  @LocalState private var current: SavedInfo?
  @LocalState private var turns: [SavedTurn] = []
  @LocalState private var query = ""
  @LocalState private var archived = false
  @LocalState private var page = 0
  @LocalState private var more = false
  @LocalState private var earlier = false
  @LocalState private var draft = ""
  @LocalState private var failure = ""
  @LocalState private var pending = false
  @LocalState private var rename = false
  @LocalState private var title = ""
  @LocalState private var confirm = ""
  @LocalState private var jump: Int?
  @LocalState private var follow = true
  @FocusState private var searching: Bool

  private var running: Bool { turns.last?.status == "generating" }
  private var scopeLabel: String { scope == "personal" ? tr("Personal", "个人") : tr("Work", "工作") }

  private func call(_ op: String, _ fields: [String: Any] = [:]) async -> Data? {
    var request = fields
    request["scope"] = scope
    request["op"] = op
    guard let data = try? JSONSerialization.data(withJSONObject: request),
          let result = await Updates.run([], script: "history.py", input: data) else { return nil }
    let bytes = Data(result.utf8)
    if let error = (try? JSONDecoder().decode(HistoryReply.self, from: bytes))?.error {
      failure = error == "schema" ? tr("Update Lemma to read this database.", "请更新应用以读取此数据库。")
        : tr("Chat changed or busy. Review before retrying.", "对话有变化或正忙。请检查后重试。")
      return nil
    }
    return bytes
  }

  private func listing() async {
    let q = query, a = archived, p = page
    guard let data = await call("list", ["query": q, "archived": a, "offset": p * 32]),
          let list = try? JSONDecoder().decode(HistoryReply.self, from: data),
          query == q, archived == a, page == p else { return }
    rows = list.items ?? []
    more = list.more == true
  }

  private func refresh(_ older: Bool = false) async {
    guard let item = current else { return }
    var fields: [String: Any] = ["id": item.id]
    if older { fields["before"] = turns.first?.seq }
    else if !turns.isEmpty {
      fields["known"] = item.rev
      fields["after"] = turns.last?.seq
    }
    let data = await call("read", fields)
    guard current?.id == item.id, current?.rev == item.rev else { return }
    guard let data, let next = try? JSONDecoder().decode(SavedInfo.self, from: data) else {
      current = nil
      turns = []
      draft = ""
      return
    }
    if older {
      turns.insert(contentsOf: next.turns ?? [], at: 0)
      earlier = next.more == true
      return
    }
    if let incoming = next.turns {
      if turns.isEmpty || next.more == true {
        turns = incoming
        earlier = next.more == true
      } else if let first = incoming.first {
        turns.removeAll { $0.seq >= first.seq }
        turns += incoming
      }
    }
    current = next
  }

  private func open(_ item: SavedInfo) {
    current = item
    turns = []
    draft = ""
    failure = ""
    earlier = false
    follow = item.match == nil
    jump = item.match
    Task {
      await refresh()
      if let target = item.match, current?.id == item.id {
        let data = await call("read", ["id": item.id, "before": target + 1])
        if let data, let found = try? JSONDecoder().decode(SavedInfo.self, from: data),
           current?.id == item.id, !turns.contains(where: { $0.seq == target }) {
          turns = found.turns ?? []
          earlier = found.more == true
        }
      }
    }
  }

  private func change(_ op: String, _ extra: [String: Any] = [:]) {
    guard !pending else { return }
    let selected = current
    var fields = extra
    if op == "create" { fields["preference"] = model } else {
      fields["id"] = selected?.id
      fields["rev"] = selected?.rev
    }
    failure = ""
    pending = true
    Task {
      defer { pending = false }
      guard let data = await call(op, fields) else { return }
      if op == "create", let item = try? JSONDecoder().decode(SavedInfo.self, from: data) {
        archived = false
        page = 0
        query = ""
        open(item)
      } else if op == "delete" || op == "clear" {
        current = nil
        turns = []
        draft = ""
      } else if op == "export",
                let text = (try? JSONDecoder().decode(HistoryReply.self, from: data))?.text {
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.plainText]
        panel.nameFieldStringValue = "Conversation.txt"
        if panel.runModal() == .OK, let url = panel.url {
          do { try text.write(to: url, atomically: true, encoding: .utf8) }
          catch { failure = tr("Could not export.", "无法导出。") }
        }
      } else { await refresh() }
      await listing()
    }
  }

  private func send(_ retry: Bool = false) {
    guard let item = current, jump == nil, !running, !pending, item.unavailable != true,
          retry || (!draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && draft.utf8.count <= 1000)
    else { return }
    let question = draft
    if !retry { draft = "" }
    failure = ""
    follow = true
    jump = nil
    pending = true
    Task {
      let result = await call(retry ? "retry" : "send",
        ["id": item.id, "rev": item.rev, "text": question, "token": UUID().uuidString.lowercased()])
      if result == nil && !retry && draft.isEmpty && current?.id == item.id { draft = question }
      pending = false
      await refresh()
      await listing()
    }
  }

  private var sidebar: some View {
    VStack(alignment: .leading, spacing: 12) {
      Text(scopeLabel + " · " + tr("Saved chats", "已保存的对话")).font(.headline)
      Button(tr("New saved chat", "新建已保存的对话")) {
        change("create", ["token": UUID().uuidString.lowercased()])
      }.keyboardShortcut("n")
      Group {
        Menu(tr("New with a source…", "新建关联资料的对话…")) {
          ForEach(scope == "personal" ? ["documents","notes","memories","inferred","profile"] : ["memories","inferred"], id: \.self) { source in
            Button(sourceName(source)) {
              change("create", ["source": source, "token": UUID().uuidString.lowercased()])
            }
          }
        }
      }
      TextField(tr("Search chats", "搜索对话"), text: $query).focused($searching)
      Picker("", selection: $archived) {
        Text(tr("Recent", "最近")).tag(false)
        Text(tr("Archive", "归档")).tag(true)
      }.labelsHidden().pickerStyle(.segmented)
      List(rows) { item in
        Button { open(item) } label: {
          VStack(alignment: .leading, spacing: 4) {
            Text(verbatim: (item.pinned == 1 ? "★ " : "") + item.display).lineLimit(2)
              .foregroundStyle(item.id == current?.id ? Color.accentColor : Color.primary)
            if let preview = item.preview { Text(verbatim: preview).font(.caption).lineLimit(2) }
            Text(Date(timeIntervalSince1970: item.updated), style: .date).font(.caption).foregroundStyle(.secondary)
          }.frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
        }.buttonStyle(.plain)
      }.listStyle(.sidebar)
      HStack {
        Button(tr("Back", "上一页")) { page -= 1 }.disabled(page == 0)
        Button(tr("More", "下一页")) { page += 1 }.disabled(!more)
      }
      Button(tr("Delete all in ", "清空") + scopeLabel, role: .destructive) { confirm = "clear" }
    }.padding().frame(width: 245).disabled(pending)
      .onChange(of: query) { _, _ in page = 0 }
      .onChange(of: archived) { _, _ in page = 0 }
      .task(id: "\(query)|\(page)|\(archived)") {
        do { try await Task.sleep(for: .milliseconds(220)) } catch { return }
        await listing()
      }
  }

  private func menu(_ item: SavedInfo) -> some View {
    Menu {
      Button(tr("Rename", "重命名")) { title = item.title; rename = true }
      Button(item.pinned == 1 ? tr("Unpin", "取消置顶") : tr("Pin", "置顶")) { change("pin") }
      Button(item.archived == 1 ? tr("Unarchive", "取消归档") : tr("Archive", "归档")) { change("archive") }
      Button(tr("Export…", "导出…")) { change("export") }
      Button(tr("Delete…", "删除…"), role: .destructive) { confirm = "delete" }
    } label: { Image(systemName: "ellipsis.circle") }.fixedSize().disabled(pending)
  }

  private var transcript: some View {
    ScrollViewReader { proxy in
      ScrollView {
        LazyVStack(alignment: .leading, spacing: 16) {
          if earlier { Button(tr("Load earlier", "加载更早消息")) { Task { await refresh(true) } } }
          ForEach(turns) { turn in
            VStack(alignment: .leading, spacing: 8) {
              Text(verbatim: turn.question).padding(12).background(.quaternary, in: RoundedRectangle(cornerRadius: 14))
                .frame(maxWidth: .infinity, alignment: .trailing)
              HStack {
                Text(name).bold()
                Text(turn.label).foregroundStyle(.secondary)
                if let actual = turn.model { Text(actual).font(.caption).foregroundStyle(.secondary).lineLimit(1) }
                Spacer()
                Text(Date(timeIntervalSince1970: turn.created), style: .time)
                Button {
                  NSPasteboard.general.clearContents()
                  NSPasteboard.general.setString(turn.answer, forType: .string)
                } label: { Image(systemName: "doc.on.doc") }.buttonStyle(.plain)
              }.font(.callout)
              SavedAnswer(text: turn.answer)
              ForEach(turn.refs, id: \.self) { ref in Text(verbatim: ref).font(.caption).foregroundStyle(.secondary) }
            }.textSelection(.enabled).id(turn.seq)
          }
          Color.clear.frame(height: 1).id("end")
            .onAppear { if jump == nil { follow = true } }
            .onDisappear { follow = false }
        }.padding(.vertical)
      }.onChange(of: turns.last?.answer) { _, _ in
        if let jump { proxy.scrollTo(jump, anchor: .top) }
        else if follow { proxy.scrollTo("end", anchor: .bottom) }
      }
      .onChange(of: jump) { _, target in
        if let target { proxy.scrollTo(target, anchor: .top) }
      }
    }
  }

  private var detail: some View {
    VStack(alignment: .leading, spacing: 10) {
      HStack {
        Text(current?.display ?? name).font(.title3.bold()).lineLimit(1)
        Spacer()
        if let item = current {
          ModelPicker(selection: Binding(get: { item.preference },
            set: { change("select", ["preference": $0]) }))
            .disabled(pending || running || item.unavailable == true)
          menu(item)
        }
        Button(tr("Done", "完成")) { dismiss() }
      }
      if let item = current {
        Text(tr("Saved on Mac · ", "保存在 Mac 上 · ") + sourceName(item.source)).foregroundStyle(.secondary)
        if item.unavailable == true {
          Text(tr("Source changed. Historical answers only. Start a new chat to use current sources.",
                  "资料已变更。仅可查看历史回答。请新建对话以使用最新资料。")).foregroundStyle(.orange)
        }
        transcript
        HStack {
          Button(tr("Latest", "最新消息")) {
            jump = nil
            follow = true
            turns = []
            Task { await refresh() }
          }
          Spacer()
          if running, let turn = turns.last {
            Button(tr("Stop", "停止")) { Task { _ = await call("stop", ["id": item.id, "turn": turn.id]) } }
              .keyboardShortcut(.escape, modifiers: [])
          } else if !turns.isEmpty {
            Button(tr("Retry / regenerate", "重试 / 重新生成")) { send(true) }.disabled(pending || jump != nil)
          }
        }
        HStack {
          TextField(tr("Continue chat…", "继续对话…"), text: $draft, axis: .vertical)
            .lineLimit(1...6).onSubmit { send() }
          Button(tr("Send", "发送")) { send() }.keyboardShortcut(.return, modifiers: .command)
            .disabled(running || pending || draft.utf8.count > 1000 || item.unavailable == true || jump != nil)
        }
      } else {
        Spacer()
        Text(tr("Choose a conversation or start a saved chat.", "请选择对话或新建已保存的对话。")).font(.title2)
        Text(tr("History stays on this Mac. Authorized browsers may read Personal chats. Memories are separate.",
                "记录保存在此 Mac 上。已授权的浏览器可以读取个人对话。记忆独立保存。")).foregroundStyle(.secondary)
        Spacer()
      }
      if !failure.isEmpty { Text(failure).foregroundStyle(.red) }
    }.padding(20).frame(maxWidth: .infinity, maxHeight: .infinity)
  }


  var body: some View {
    HStack(spacing: 0) { sidebar; Divider(); detail }
      .frame(minWidth: 760, idealWidth: 920, minHeight: 480, idealHeight: 630)
      .background(Button("") { searching = true }.keyboardShortcut("f").hidden())
      .task {
        var tick = 0
        while !Task.isCancelled {
          if tick % 5 == 0 { await listing() }
          await refresh()
          tick += 1
          do { try await Task.sleep(for: .milliseconds(running || pending ? 500 : 1500)) } catch { return }
        }
      }
      .alert(tr("Rename chat", "重命名对话"), isPresented: $rename) {
        TextField(tr("Title", "标题"), text: $title)
        Button(tr("Save", "保存")) { change("rename", ["title": title]) }
        Button(tr("Cancel", "取消"), role: .cancel) {}
      }
      .alert(tr("Delete saved history in ", "删除已保存的对话 · ") + scopeLabel + "?",
             isPresented: Binding(get: { !confirm.isEmpty }, set: { if !$0 { confirm = "" } })) {
        Button(tr("Delete", "删除"), role: .destructive) {
          if confirm == "clear" { change("clear", ["confirm": scope]) }
          else if let item = current { change("delete", ["confirm": item.id]) }
        }
        Button(tr("Cancel", "取消"), role: .cancel) {}
      } message: {
        Text(confirm == "clear" ? tr("Includes all archived chats. Memories remain.", "包括所有已归档对话。记忆保留。")
             : tr("Only this chat will be deleted. Memories remain.", "仅删除本次对话。记忆保留。"))
      }
  }
}

private struct SavedAnswer: View {
  let text: String
  var body: some View {
    let blocks = text.components(separatedBy: "```")
    ForEach(blocks.indices, id: \.self) { index in
      if index % 2 == 0 {
        Text(formatted(blocks[index])).lineSpacing(4)
      } else {
        let code = blocks[index].split(separator: "\n", maxSplits: 1, omittingEmptySubsequences: false).last.map(String.init) ?? ""
        Button(tr("Copy code", "复制代码")) {
          NSPasteboard.general.clearContents()
          NSPasteboard.general.setString(code, forType: .string)
        }
        ScrollView(.horizontal) { Text(verbatim: code).font(.system(.body, design: .monospaced)) }
      }
    }
  }

  private func formatted(_ value: String) -> AttributedString {
    var output = (try? AttributedString(markdown: value, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(value)
    output.link = nil
    return output
  }
}
