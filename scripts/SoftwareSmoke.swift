// Exercise the actual mobile DOM and JS in Apple's WebKit with fictional responses.
import AppKit
import WebKit

@main struct SoftwareSmoke {
  @MainActor static func main() async throws {
    _ = NSApplication.shared
    let root = URL(fileURLWithPath: CommandLine.arguments[1])
    let script = try String(contentsOf: root.appendingPathComponent("app.js"), encoding: .utf8)
    for locale in ["", "zh-Hans/"] {
      let config = WKWebViewConfiguration()
      config.websiteDataStore = .nonPersistent()
      let page = WKWebView(frame: NSRect(x: 0, y: 0, width: 375, height: 667), configuration: config)
      let html = try String(contentsOf: root.appendingPathComponent(locale + "index.html"), encoding: .utf8)
        .replacingOccurrences(of: "<script src=\"/app.js\" defer></script>", with: "")
        .replacingOccurrences(of: "<link rel=\"stylesheet\" href=\"/style.css\">", with: "")
      page.loadHTMLString(html, baseURL: URL(string: "https://demo.invalid/"))
      for _ in 0..<200 {
        if !page.isLoading, (try? await page.evaluateJavaScript("!!document.getElementById('software')")) as? Bool == true {
          break
        }
        try await Task.sleep(nanoseconds: 50_000_000)
      }
      let check = """
      const sample = {current:'v0.7.3',channel:'stable',channels:['stable','rc'],phase:'idle'};
      signed = async path => path === '/updates' ? {...sample,phase:'awaiting',
        release:{version:'v0.8.0-rc.1',commit:'1234567890',date:'2026-01-01',
          en:'Preview <img>',zh:'预览 <img>'},confirmation:{action:'install'}} : sample;
      display({name:'Demo'});
      panel.showModal();
      await software('/updates');
      const expected = document.documentElement.lang === 'zh-Hans' ? '预览' : 'Preview';
      const reviewed = panel.open && el('changes').textContent.includes(expected)
        && !el('changes').querySelector('img') && el('actions').children.length === 2;
      await software('/cancel');
      return reviewed && el('review').hidden && el('channel').value === 'stable';
      """
      let result = try await page.callAsyncJavaScript(script + "\n" + check, arguments: [:],
                                                     in: nil, contentWorld: .page)
      guard result as? Bool == true else { fatalError("Software update review failed") }
    }
    print("English and Simplified Chinese WebKit update review passed.")
  }
}
