import SwiftUI

struct MemoryView: View {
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
