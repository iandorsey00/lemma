import AppKit
import SwiftUI

private struct LegacyMemory: View {
  @ObservedObject var app: Controller
  @LocalState private var editing: Fact?
  @LocalState private var deleting: Fact?
  @LocalState private var text = ""
  @LocalState private var kind = "fact"
  @LocalState private var docs = false

  @LocalState private var clearing = false
  private func reset() {
    editing = nil
    text = ""
    kind = "fact"
    docs = false
  }

  var body: some View {
    VStack(alignment: .leading, spacing: 16) {
      HStack {
        Text(app.scope == "personal" ? tr("Personal memory", "个人记忆") : tr("Work memory", "工作记忆")).font(.title2.bold())
        Spacer()
        Button(tr("Delete all memories", "删除所有记忆"), role: .destructive) { clearing = true }
          .disabled(app.busy || app.facts.isEmpty)
          .alert(tr("Delete all saved memories in this scope?", "删除当前空间中的所有记忆？"), isPresented: $clearing) {
            Button(tr("Delete all", "全部删除"), role: .destructive) { reset(); app.deleteMemories() }
            Button(tr("Cancel", "取消"), role: .cancel) {}
          } message: {
            Text((app.scope == "personal" ? tr("Personal", "个人") : tr("Work", "工作")) +
              tr(" · This also clears this chat and draft. Cannot be undone. Files and other scopes are unchanged.",
                 " · 还会清空本次对话和草稿。此操作不可撤销。文件及其他空间不受影响。"))
          }
        Button(tr("Done", "完成")) { app.memoryVisible = false }.keyboardShortcut(.cancelAction)
      }
      Text(
        tr("Editing marks a memory as user saved and keeps its topic filter. Changes reset recent context. Delete related messages separately in Saved chats.", "编辑后，记忆将标记为手动保存，并保留主题筛选条件。修改会重置最近的上下文。请在已保存的对话中单独删除相关记录。")
      )
      .foregroundStyle(.secondary)
      List(app.facts) { fact in
        HStack {
          VStack(alignment: .leading, spacing: 5) {
            Text(verbatim: fact.text).textSelection(.enabled)
            Text(term(fact.kind) + "  ·  " + (fact.source == "user" ? tr("User saved", "手动保存") : term(fact.source)) + (fact.docs ? tr("  ·  Chat and documents", "  ·  聊天和文档") : tr("  ·  Chat only", "  ·  仅聊天")))
              .font(.caption).foregroundStyle(.secondary)
          }
          Spacer()
          Button(tr("Edit", "编辑")) {
            editing = fact
            text = fact.text
          }
          Button {
            deleting = fact
          } label: {
            Image(systemName: "trash")
          }.help(tr("Forget", "忘记"))
        }.buttonStyle(.borderless).padding(.vertical, 6)
      }
      .overlay {
        if app.facts.isEmpty && !app.busy { Text(tr("No saved memories", "还没有保存的记忆")).foregroundStyle(.secondary) }
      }
      .clipShape(RoundedRectangle(cornerRadius: 10))
      if let error = app.error { Text(error).foregroundStyle(.red) }
      Text(editing == nil ? tr("New memory", "新建记忆") : tr("Edit memory", "编辑记忆")).font(.headline)
      TextField(tr("A preference, project or fact", "输入偏好、项目或事实"), text: $text).textFieldStyle(.roundedBorder)
      HStack {
        if editing == nil {
          Picker(tr("Category", "类别"), selection: $kind) {
            ForEach(["fact", "interest", "preference", "project", "relationship"], id: \.self) {
              Text(term($0)).tag($0)
            }
          }.labelsHidden().frame(width: 135)
          Toggle(tr("Use in research", "用于文档问答"), isOn: $docs)
        } else {
          Button(tr("Cancel edit", "取消编辑")) { reset() }
        }
        Spacer()
        Text("\(text.utf8.count)/512").font(.caption.monospacedDigit()).foregroundStyle(.secondary)
        Button(tr("Save", "保存")) {
          app.update(
            editing == nil ? "add" : "correct", id: editing?.id ?? "", text: text, kind: kind,
            docs: docs
          ) { reset() }
        }.buttonStyle(.borderedProminent).disabled(
          text.trimmingCharacters(in: .whitespaces).isEmpty || text.utf8.count > 512)
      }
    }
    .padding(24).frame(width: 580, height: 520).disabled(app.busy)
    .onAppear { app.memories() }
    .interactiveDismissDisabled(app.busy)
    .alert(
      tr("Forget this memory?", "要忘记这条记忆吗？"),
      isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
      presenting: deleting
    ) { fact in
      Button(tr("Forget", "忘记"), role: .destructive) { app.update("forget", id: fact.id) { reset() } }
      Button(tr("Cancel", "取消"), role: .cancel) {}
    } message: {
      Text(verbatim: $0.text)
    }
  }
}

private func term(_ key: String) -> String {
  tr(key.capitalized, ["fact":"事实","interest":"兴趣","preference":"偏好","project":"项目","relationship":"关系","confirmed":"已确认","inferred":"推测"][key] ?? key)
}

private struct Entry: Decodable, Identifiable {
  let id, text, category, source, origin, state: String
  let updated: Double
  let pinned: Bool
  let conflicts: [String]?
  let expires, review, chat, turn: String?
  var pending: Bool { state == "pending" }
  var due: Bool {
    guard let review, !review.isEmpty else { return false }
    let format = DateFormatter()
    format.locale = Locale(identifier: "en_US_POSIX")
    format.dateFormat = "yyyy-MM-dd"
    return review <= format.string(from: Date())
  }
}

private struct Usage: Decodable {
  let count, used, limit, budget: Int

  var summary: String {
    let free = limit - count, bytes = budget - used
    return tr("\(count)/\(limit) entries · \(used)/\(budget) UTF-8 bytes · \(free) entries and \(bytes) bytes left",
              "\(count)/\(limit) 条 · \(used)/\(budget) UTF-8 字节 · 剩余 \(free) 条，\(bytes) 字节")
  }
}

private struct CollectionReply: Decodable {
  let usage: Usage?
  let rev: Int
  let enabled: Bool
  let rows: [Entry]
  let policy: String?
  let muted: [String]?
}

private func filterLabel(_ key: String) -> String {
  switch key {
  case "inferred": return tr("Status · Tentative","状态 · 未确认")
  case "inference": return tr("Category · Inference","类别 · 推测")
  default: return labelFor(key)
  }
}

private func labelFor(_ value: String) -> String {
  let terms = ["identity":"身份","preference":"偏好","knowledge":"知识","episodic":"事件","inference":"推测",
               "user":"手动保存","confirmed":"已确认","inferred":"未确认推测","suggested":"建议","pending":"待审核",
               "archived":"已归档","outdated":"已过时","expired":"已到期","active":"有效","legacy":"原有记录",
               "manual":"手动","saved":"已保存的对话","edited":"手动编辑","reviewed":"已审核","all":"全部",
               "explicit":"仅明确请求","selective":"精选","occasional":"每次一条","off":"关闭","due":"待复查"]
  return tr(value.capitalized, terms[value] ?? value)
}

struct MemoryView: View {
  @ObservedObject var app: Controller
  @LocalState private var book: CollectionReply?
  @LocalState private var search = ""
  @LocalState private var filter = "all"
  @LocalState private var pending: [String: Any]?
  @LocalState private var preview = ""
  @LocalState private var busy = false
  @LocalState private var notice = ""
  @LocalState private var editing: Entry?
  @LocalState private var composing = false
  @LocalState private var text = ""
  @LocalState private var category = "knowledge"
  @LocalState private var expires = ""
  @LocalState private var review = ""
  @LocalState private var replace = ""
  @LocalState private var docs = false
  private let categories = ["identity","preference","knowledge","episodic","inference"]

  private func send(_ fields: [String: Any]) async -> Data? {
    var body = fields
    body["scope"] = app.scope
    body["memory"] = true
    guard let input = try? JSONSerialization.data(withJSONObject: body),
          let result = await Updates.run([], script: "history.py", input: input) else { return nil }
    return Data(result.utf8)
  }

  private func refresh(_ change: [String: Any]? = nil) {
    guard !busy else { return }
    busy = true
    notice = ""
    Task {
      defer { busy = false }
      if let change {
        let data = await send(change) ?? Data()
        let reply = (try? JSONSerialization.jsonObject(with: data)) as? [String:Any]
        if reply?["ok"] as? Bool == true {
          notice = tr("Memory updated.", "记忆已更新。")
          composing = false
          editing = nil
          text = ""
        } else if let reason = reply?["error"] as? String, ["bytes","count","legacy"].contains(reason) {
          switch reason {
          case "count": notice = tr("All 500 slots used. Edit, replace or forget an entry.", "已满 500 条。请编辑、替换或删除一条。")
          case "bytes": notice = tr("Over 65,536 UTF-8 bytes. Shorten an entry.", "超出 65,536 个 UTF-8 字节。请缩短内容。")
          default: notice = tr("Legacy limit exceeded. Resolve entries over 50 or 4,096 bytes.", "超出旧版限制。请先处理超过 50 条或 4,096 字节的记忆。")
          }
        } else {
          notice = tr("Change unconfirmed. Review dates, duplicates, limits and the latest records.", "未确认更改。请检查日期、重复项、容量及最新记录。")
          composing = false
        }
      }
      guard let data = await send(["op":"list"]),
            let next = try? JSONDecoder().decode(CollectionReply.self, from: data) else {
        book = nil
        notice = tr("Could not read memory. Check the version and permissions.", "无法读取记忆。请检查版本和权限。")
        return
      }
      book = next
    }
  }

  private func ask(_ op: String, _ summary: String, _ fields: [String: Any] = [:]) {
    guard let book else { return }
    preview = summary
    if ["remove","forget","clear"].contains(op) {
      preview += tr("\nSource conversations will remain.", "\n原始对话仍会保留。")
    }
    pending = fields.merging(["op":op,"confirm":op,"rev":book.rev]) { _, new in new }
  }

  private func edit(_ entry: Entry?) {
    editing = entry
    text = entry?.text ?? ""
    category = entry?.category ?? "knowledge"
    expires = entry?.expires ?? ""
    review = entry?.review ?? ""
    replace = ""
    docs = false
    composing = true
  }

  private var shown: [Entry] {
    (book?.rows ?? []).filter { row in
      (filter == "all" || [row.category,row.source,row.state].contains(filter) || (filter == "due" && row.due))
        && (search.isEmpty || row.text.localizedCaseInsensitiveContains(search) || "#"+row.id == search)
    }.sorted {
      if $0.pending != $1.pending { return $0.pending }
      if $0.pinned != $1.pinned { return $0.pinned }
      return $0.updated > $1.updated
    }
  }

  private func row(_ item: Entry) -> some View {
    HStack {
      VStack(alignment: .leading, spacing: 5) {
        Text(verbatim: (item.pinned ? "★ " : "") + item.text).textSelection(.enabled)
        Text((item.pending ? "" : "#"+item.id+" · ") + [item.category,item.source,item.state,item.origin].map(labelFor).joined(separator:" · "))
          .font(.caption).foregroundStyle(.secondary)
        HStack {
          Text(Date(timeIntervalSince1970: item.updated), style: .date)
          if item.due { Text(tr("Review due", "待复查")).foregroundStyle(.orange) }
          if let list = item.conflicts, !list.isEmpty {
            Text(tr("Compare with ", "对比 ") + list.map { "#"+$0 }.joined(separator:", "))
          }
        }.font(.caption)
        if let chat = item.chat, !chat.isEmpty {
          Text(verbatim: tr("Source IDs · ", "来源编号 · ") + chat + " / " + (item.turn ?? ""))
            .font(.caption2).textSelection(.enabled)
        }
      }
      Spacer()
      Button(item.pending ? tr("Review", "审核") : tr("Edit", "编辑")) { edit(item) }
      Menu {
        if item.pending {
          Button(tr("Dismiss", "忽略")) { ask("dismiss", item.text, ["id":item.id]) }
          Button(tr("Mute this category", "不再建议此类别")) { ask("mute", labelFor(item.category), ["id":item.id]) }
        } else {
          if item.source == "inferred" {
            Button(tr("Confirm as fact", "确认为事实")) { ask("confirm", item.text, ["id":item.id]) }
          }
          Button(item.pinned ? tr("Unpin", "取消置顶") : tr("Pin", "置顶")) { ask("pin", item.text, ["id":item.id]) }
          ForEach(["active","archived","outdated"], id: \.self) { state in
            Button(labelFor(state)) { ask(state, item.text, ["id":item.id]) }
          }
          Button(tr("Forget", "忘记"), role: .destructive) { ask("forget", item.text, ["id":item.id]) }
        }
      } label: { Image(systemName:"ellipsis.circle") }.accessibilityLabel(tr("Memory actions","记忆操作")).fixedSize()
    }.buttonStyle(.borderless).padding(.vertical, 4)
  }

  private var editor: some View {
    VStack(alignment:.leading, spacing:10) {
      Text(tr("Review exact wording. Saving retains a separate copy after chat deletion.", "请核对原文。保存后即使删除对话也会单独保留。"))
      TextField(tr("Memory", "记忆"), text:$text).textFieldStyle(.roundedBorder)
      Picker(tr("Category", "类别"), selection:$category) {
        ForEach(categories, id: \.self) { Text(labelFor($0)).tag($0) }
      }
      HStack {
        TextField(tr("Review · YYYY-MM-DD", "复查 · YYYY-MM-DD"), text:$review)
        TextField(tr("Expires · YYYY-MM-DD", "到期 · YYYY-MM-DD"), text:$expires)
        Text("\(text.utf8.count)/512").font(.caption).accessibilityLabel(tr("UTF-8 bytes", "UTF-8 字节"))
      }
      if editing == nil || editing?.pending == true {
        Picker(tr("Correction", "更正"), selection:$replace) {
          Text(tr("Keep both", "同时保留")).tag("")
          ForEach((book?.rows ?? []).filter { !$0.pending }) { old in
            Text(verbatim: "#"+old.id+" "+old.text).tag(old.id)
          }
        }
        Toggle(tr("Allow use in document research", "允许用于文档问答"), isOn:$docs)
      }
      HStack {
        Button(tr("Cancel", "取消")) { composing = false }
        Spacer()
        Button(tr("Save", "保存")) {
          let op = editing == nil ? "add" : editing?.pending == true ? "approve" : "edit"
          let old = book?.rows.first { $0.id == replace }
          ask(op, text + (old.map { tr("\nReplaces and deletes · ", "\n替换并删除 · ") + $0.text } ?? ""),
              ["id":editing?.id ?? "", "text":text, "category":category, "replace":replace, "docs":docs,
               "expires":expires, "review":review])
        }.buttonStyle(.borderedProminent).disabled(text.isEmpty || text.utf8.count > 512)
      }
    }.padding(14).background(.quaternary, in: RoundedRectangle(cornerRadius:12))
  }

  private func exportApproved() {
    let panel = NSSavePanel()
    panel.nameFieldStringValue = "Approved.txt"
    guard panel.runModal() == .OK, let url = panel.url else { return }
    let expected = book?.rev
    Task {
      guard let data = await send(["op":"list"]),
            let current = try? JSONDecoder().decode(CollectionReply.self, from:data),
            current.rev == expected, book?.rev == expected else { refresh(); return }
      let approved = Set(current.rows.filter { $0.state == "active" && $0.source != "inferred" && $0.category != "inference" }.map { $0.id })
      let lines = shown.filter { approved.contains($0.id) }.map { $0.text }
      do { try lines.joined(separator:"\n").write(to:url, atomically:true, encoding:.utf8) }
      catch { notice = tr("Export failed", "导出失败") }
    }
  }

  private var advanced: some View {
    VStack(alignment:.leading, spacing:12) {
      HStack {
        Text(app.scope == "personal" ? tr("Personal memory","个人记忆") : tr("Work memory","工作记忆")).font(.title2.bold())
        Spacer()
        Menu(tr("Suggestions","记忆建议") + " · " + labelFor(book?.policy ?? "off")) {
          ForEach(["off","explicit","occasional","selective"], id: \.self) { mode in
            Button(labelFor(mode)) { ask("policy", labelFor(mode), ["policy":mode]) }
          }
          Button(tr("Unmute categories","恢复类别建议")) { ask("unmute", (book?.muted ?? []).map(labelFor).joined(separator:", ")) }
        }.fixedSize()
        Button(tr("Done","完成")) { app.memoryVisible = false }
      }
      if let usage = book?.usage {
        Text(usage.summary).font(.callout.monospacedDigit())
        Text(tr("Inactive and expired entries count. Older apps require a separate downgrade before reading this format.", "归档、过时和到期记录均占用容量。旧版应用读取前需单独降级格式。")).font(.caption)
      }
      Text(tr("Only approved memories are saved from chats. Inferences remain tentative. Deleting memory leaves chat history intact.",
              "对话中的记忆需审核后保存。推测未经确认。删除记忆不会删除对话。")).foregroundStyle(.secondary)
      HStack {
        TextField(tr("Search text or #ID", "搜索文字或编号"), text:$search)
        Picker(tr("Filter","筛选"), selection:$filter) {
          ForEach(["all","pending","user","confirmed","inferred","due","expired","archived","outdated"]+categories, id: \.self) {
            Text(filterLabel($0)).tag($0)
          }
        }.labelsHidden().frame(width:145)
        Button(tr("Add","新建")) { edit(nil) }
        Menu {
          Button(tr("Refresh","刷新")) { refresh() }
          Button(tr("Export approved results","导出已确认结果")) { exportApproved() }
          Button(tr("Forget matching memories","忘记匹配的记忆")) {
            let matches = shown.filter { !$0.pending }
            ask("remove", matches.map { $0.text }.joined(separator:"\n"), ["ids":matches.map { $0.id }])
          }.disabled(search.isEmpty)
          Button(tr("Clear scope","清空当前空间"), role:.destructive) {
            ask("clear", tr("Delete every memory in this scope?","删除当前空间的全部记忆？"))
          }
          Button(tr("Return to legacy format","恢复旧格式")) {
            ask("legacy",tr("Verify a backup first. Removes origins, categories, review dates and settings. Legacy retrieval can expose more memories. Resolve inactive and expiring records and meet the 50 entry and 4,096 byte limits.","请先验证备份。来源、类别、复查日期和设置将丢失。旧版检索可能读取更多记忆。请处理非活动和到期记录，并满足 50 条和 4,096 字节的限制。"))
          }
        } label: { Image(systemName:"ellipsis.circle") }.accessibilityLabel(tr("Memory actions","记忆操作")).fixedSize()
      }.disabled(composing)
      List(shown) { item in row(item) }
      if composing { editor }
    }.frame(width:660,height:540)
  }

  var body: some View {
    VStack(alignment:.leading) {
      if let book {
        if book.enabled { advanced }
        else {
          let scopeName = app.scope == "personal" ? tr("Personal", "个人") : tr("Work", "工作")
          Text(scopeName).font(.headline)
          Button(tr("Enable advanced memory…", "启用高级记忆…")) {
            ask("enable",scopeName + " · " + tr("Verify a backup first and upgrade both clients. Older versions cannot read this format. Only explicit requests are suggested initially.",
                            "请先验证备份并升级两个客户端。旧版本无法读取此格式。默认只建议明确请求。"))
          }
          LegacyMemory(app:app)
        }
      } else { Button(tr("Reload","重新加载")) { refresh() } }
      if !notice.isEmpty { Text(notice).font(.callout) }
    }.padding(18).disabled(busy || app.busy).interactiveDismissDisabled(busy)
      .onAppear { refresh() }
      .alert(tr("Confirm memory change?", "确认更改记忆？"), isPresented:Binding(get:{pending != nil},set:{if !$0 { pending = nil }}),
             presenting:pending) { change in
        Button(tr("Confirm","确认")) { refresh(change) }
        Button(tr("Cancel","取消"),role:.cancel) {}
      } message: { _ in Text(verbatim:preview) }
  }
}
