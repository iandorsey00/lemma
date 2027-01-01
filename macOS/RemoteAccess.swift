import AppKit
import SwiftUI
import UniformTypeIdentifiers

private struct RemoteState: Decodable {
  let paired: Bool?
  let upgrade: Bool?
  let generation: String?
  let revision: String?
  let access: [String]?
  let history: [String]?
  let memory: [String]?
  let memorySupported: Bool?
  let historySupported: Bool?
  let libraries: [String: [String]]?
}

private enum RemoteSource: String, CaseIterable {
  case profile, memories, inferred, notes, documents

  var label: String {
    switch self {
    case .profile: return tr("Personal profile", "个人资料")
    case .memories: return tr("Saved memories", "已确认的记忆")
    case .inferred: return tr("Unconfirmed inferences", "未经确认的推测")
    case .notes: return tr("Reference notes", "参考笔记")
    case .documents: return tr("Documents", "文档")
    }
  }
}

struct RemoteAccessSheet: View {
  @Environment(\.dismiss) private var dismiss
  @LocalState private var state: RemoteState?
  @LocalState private var library = RemoteSource.documents
  @LocalState private var busy = false
  @LocalState private var failed = false
  @LocalState private var removing: String?

  private func request(_ action: String, fields: [String: Any] = [:]) {
    guard !busy else { return }
    var body = fields
    body["action"] = action
    body["generation"] = state?.generation
    body["revision"] = state?.revision
    guard let input = try? JSONSerialization.data(withJSONObject: body) else { return }
    busy = true
    failed = false
    Task {
      defer { busy = false }
      guard let reply = await Updates.run([], script: "remote_settings.py", input: input),
            let result = try? JSONDecoder().decode(RemoteState.self, from: Data(reply.utf8)) else {
        failed = true
        return
      }
      state = result
    }
  }

  private func choose(folder: Bool) {
    let panel = NSOpenPanel()
    panel.canChooseFiles = !folder
    panel.canChooseDirectories = folder
    panel.resolvesAliases = false
    if !folder { panel.allowedContentTypes = [.plainText, UTType(filenameExtension: "md") ?? .text] }
    panel.prompt = tr("Approve copy", "批准复制")
    panel.message = tr("Copy into the selected library. A browser with access can use these copies immediately.",
                       "将副本存入所选资料库。已授权的浏览器可立即使用这些副本。")
    if panel.runModal() == .OK, let url = panel.url {
      request("add", fields: ["mode": library.rawValue, "path": url.path, "folder": folder])
    }
  }

  private var permissions: some View {
    Section {
      ForEach(RemoteSource.allCases, id: \.rawValue) { source in
        Toggle(source.label, isOn: Binding(
          get: { state?.access?.contains(source.rawValue) == true },
          set: { enabled in
            var access = Set(state?.access ?? [])
            if enabled { access.insert(source.rawValue) } else { access.remove(source.rawValue) }
            request("access", fields: ["access": access.sorted()])
          }))
      }
      Button(tr("Turn off all sources", "关闭全部资料访问")) {
        request("access", fields: ["access": [String]()])
      }.disabled(state?.access?.isEmpty != false)
    } header: {
      Text(tr("Paired browser · Personal", "已配对的浏览器 · 个人"))
    } footer: {
      Text(tr("Changes apply immediately. Reload Safari to refresh available sources. Each question starts in temporary mode.",
              "更改立即生效。请刷新 Safari 查看可用资料。每次提问默认使用临时模式。"))
    }
  }

  private var memoryPermissions: some View {
    Section {
      ForEach(["read", "write"], id: \.self) { key in
        Toggle(key == "read" ? tr("Review memories", "查看记忆") : tr("Approve, edit and forget", "确认、编辑和忘记"),
          isOn: Binding(get: { state?.memory?.contains(key) == true }, set: { enabled in
            var next = Set(state?.memory ?? [])
            if enabled { next.insert(key) } else if key == "read" { next.removeAll() } else { next.remove(key) }
            request("memory", fields: ["memory": next.sorted()])
          })).disabled(key == "write" && state?.memory?.contains("read") != true)
      }
    } header: { Text(tr("Manage Personal memory", "管理个人记忆")) }
    footer: { Text(tr("Requires advanced memory and saved memory access. Suggestions also require saved chat reading. Inferences need their own grant.",
      "需启用高级记忆并授权访问已确认的记忆。查看建议还需读取已保存的对话。推测需要单独授权。")) }
  }

  private var historyPermissions: some View {
    Section {
      let labels = ["read": tr("Read saved chats", "读取已保存的对话"),
                    "write": tr("Create, continue and stop", "新建、继续和停止"),
                    "organize": tr("Rename, pin and archive", "重命名、置顶和归档"),
                    "delete": tr("Delete chats", "删除对话"),
                    "export": tr("Export chats", "导出对话")]
      ForEach(["read", "write", "organize", "delete", "export"], id: \.self) { key in
        Toggle(labels[key] ?? key, isOn: Binding(get: { state?.history?.contains(key) == true },
          set: { enabled in
            var next = Set(state?.history ?? [])
            if enabled { next.insert(key) } else if key == "read" { next.removeAll() } else { next.remove(key) }
            request("history", fields: ["history": next.sorted()])
          }))
          .disabled(key != "read" && state?.history?.contains("read") != true)
      }
    } header: { Text(tr("Saved chats · Personal only", "已保存的对话 · 仅个人")) }
      footer: { Text(tr("Reading includes past messages. Source-linked chats also require that source. Turning off reading removes every chat grant.",
                        "读取权限包含过去的消息。关联资料的对话还需对应权限。关闭读取将取消所有对话授权。")) }
  }

  private var libraries: some View {
    Section {
      Picker(tr("Library", "资料库"), selection: $library) {
        Text(RemoteSource.documents.label).tag(RemoteSource.documents)
        Text(RemoteSource.notes.label).tag(RemoteSource.notes)
      }.pickerStyle(.segmented)
      HStack {
        Button(tr("Add file…", "添加文件…")) { choose(folder: false) }
        Button(tr("Add folder…", "添加文件夹…")) { choose(folder: true) }
      }
      Text(tr("Copies .txt and .md files once, excluding subfolders and links. Changes to originals stay private.",
              "仅复制一次 .txt 和 .md 文件，不含子文件夹和链接。原件后续的更改不会共享。"))
        .font(.callout).foregroundStyle(.secondary)
      let names = state?.libraries?[library.rawValue] ?? []
      if state?.libraries?[library.rawValue] == nil {
        Text(tr("Library unavailable. Check folder access.", "资料库不可用，请检查文件夹权限。")).foregroundStyle(.red)
      } else if names.isEmpty { Text(tr("No approved copies", "暂无已批准的副本")).foregroundStyle(.secondary) }
      ForEach(names, id: \.self) { name in
        HStack {
          Text(verbatim: name).lineLimit(1).truncationMode(.middle)
          Spacer()
          Button(tr("Remove", "移除"), role: .destructive) { removing = name }
        }
      }
    } header: { Text(tr("Read-only libraries", "只读资料库")) }
  }

  var body: some View {
    VStack(alignment: .leading, spacing: 12) {
      Text(tr("Remote access", "远程访问")).font(.title2.bold())
      if state?.paired == true {
        Form {
          permissions
          if state?.memorySupported == true || state?.memory?.isEmpty == false { memoryPermissions }
          if state?.historySupported == true { historyPermissions }
          else {
            Text(tr("Saved chats require the 0.9 worker.", "已保存的对话需要 0.9 版网页服务。"))
            if state?.history?.isEmpty == false {
              Button(tr("Revoke saved chat access", "撤销对话权限")) {
                request("history", fields: ["history": [String]()])
              }
            }
          }
          libraries
        }.formStyle(.grouped).disabled(busy)
      } else if state?.upgrade == true {
        Text(tr("Install web worker 0.8.0 or later in Updates.", "请在更新中安装 0.8.0 或更高版本的网页服务。"))
      } else if state?.paired == false {
        Text(tr("Pair a browser with this account first.", "请先将浏览器与此账户配对。"))
      }
      if failed {
        Text(tr("Couldn’t confirm changes. Refresh and check pairing, file sizes and duplicate names.",
                "无法确认更改。请刷新并检查配对状态、文件大小及重名文件。"))
          .foregroundStyle(.red)
      }
      HStack {
        Button(tr("Refresh", "刷新")) { request("status") }
        if busy { ProgressView().controlSize(.small) }
        Spacer()
        Button(tr("Done", "完成")) { dismiss() }.keyboardShortcut(.cancelAction)
      }.disabled(busy)
    }
    .padding(20).frame(width: 500, height: state?.paired == true ? 600 : 180)
    .interactiveDismissDisabled(busy)
    .onAppear { request("status") }
    .alert(tr("Remove from remote access?", "从远程访问中移除？"),
           isPresented: Binding(get: { removing != nil }, set: { if !$0 { removing = nil } }),
           presenting: removing) { name in
      Button(tr("Remove", "移除"), role: .destructive) {
        request("remove", fields: ["mode": library.rawValue, "name": name])
      }
      Button(tr("Cancel", "取消"), role: .cancel) {}
    } message: { name in
      Text(name + "\n" + tr("The copy will be archived privately on this Mac. The original stays in place.",
                            "副本将私密归档在此 Mac 上，原件保留在原处。"))
    }
  }
}
