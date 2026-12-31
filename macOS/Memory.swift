import SwiftUI

struct MemoryView: View {
  @ObservedObject var app: Controller
  @LocalState private var editing: Fact?
  @LocalState private var deleting: Fact?
  @LocalState private var text = ""
  @LocalState private var kind = "fact"
  @LocalState private var docs = false

  private func reset() {
    editing = nil
    text = ""
    kind = "fact"
    docs = false
  }

  var body: some View {
    VStack(alignment: .leading, spacing: 16) {
      HStack {
        Text(app.scope.capitalized + " memory").font(.title2.bold())
        Spacer()
        Button("Done") { app.memoryVisible = false }.keyboardShortcut(.cancelAction)
      }
      Text(
        "Only entries you save here or through the CLI persist. Changes reset the model’s recent context."
      )
      .foregroundStyle(.secondary)
      List(app.facts) { fact in
        HStack {
          VStack(alignment: .leading, spacing: 5) {
            Text(verbatim: fact.text).textSelection(.enabled)
            Text(fact.kind.capitalized + (fact.docs ? "  ·  Chat and documents" : "  ·  Chat only"))
              .font(.caption).foregroundStyle(.secondary)
          }
          Spacer()
          Button("Edit") {
            editing = fact
            text = fact.text
          }
          Button {
            deleting = fact
          } label: {
            Image(systemName: "trash")
          }.help("Forget")
        }.buttonStyle(.borderless).padding(.vertical, 6)
      }
      .overlay {
        if app.facts.isEmpty && !app.busy { Text("No saved memories").foregroundStyle(.secondary) }
      }
      .clipShape(RoundedRectangle(cornerRadius: 10))
      if let error = app.error { Text(error).foregroundStyle(.red) }
      Text(editing == nil ? "New memory" : "Edit memory").font(.headline)
      TextField("A preference, project or fact", text: $text).textFieldStyle(.roundedBorder)
      HStack {
        if editing == nil {
          Picker("Category", selection: $kind) {
            ForEach(["fact", "interest", "preference", "project", "relationship"], id: \.self) {
              Text($0.capitalized)
            }
          }.labelsHidden().frame(width: 135)
          Toggle("Use in research", isOn: $docs)
        } else {
          Button("Cancel edit") { reset() }
        }
        Spacer()
        Text("\(text.utf8.count)/512").font(.caption.monospacedDigit()).foregroundStyle(.secondary)
        Button("Save") {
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
      "Forget this memory?",
      isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
      presenting: deleting
    ) { fact in
      Button("Forget", role: .destructive) { app.update("forget", id: fact.id) { reset() } }
      Button("Cancel", role: .cancel) {}
    } message: {
      Text(verbatim: $0.text)
    }
  }
}
