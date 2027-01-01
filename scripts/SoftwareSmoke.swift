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
      let css = try String(contentsOf: root.appendingPathComponent("style.css"), encoding: .utf8)
      let html = try String(contentsOf: root.appendingPathComponent(locale + "index.html"), encoding: .utf8)
        .replacingOccurrences(of: "<script src=\"/app.js\" defer></script>", with: "")
        .replacingOccurrences(of: "<link rel=\"stylesheet\" href=\"/style.css\">", with: "<style>" + css + "</style>")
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
      display({name:'Demo',history:['read','write']});
      const cn = document.documentElement.lang === 'zh-Hans';
      if (el('models').hidden || el('chosen').textContent !== (cn?'高质量':'Quality')) return false;
      if (el('historyButton').hidden || !el('titleBar').textContent.includes(cn?'临时':'Temporary')) return false;
      if (!el('update').hidden || !el('settingsButton').getAttribute('aria-label')) return false;
      if (!document.querySelector('link[rel=manifest]') || !document.querySelector('link[rel=apple-touch-icon]')) return false;
      question.value='输入';
      question.dispatchEvent(new Event('compositionstart'));
      el('chat').requestSubmit();
      if (liveKey || question.value!=='输入') return false;
      question.dispatchEvent(new Event('compositionend'));
      el('theme').value='dark';
      el('size').value='large';
      paint();
      if(document.documentElement.dataset.theme!=='dark')return false;
      selected={id:'sample',title:'旅行',rev:2,source:''};
      timeline=[{id:'turn',seq:1,question:'Hello',status:'completed',answer:'**蓝色** <img src=x>',created:123}];
      renderTimeline(true);
      const saved = el('titleBar').textContent.includes(cn?'已保存':'Saved')
        && el('log').querySelector('b')?.textContent==='蓝色' && !el('log').querySelector('img');
      temporary();
      if (!saved || el('log').children.length) return false;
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
