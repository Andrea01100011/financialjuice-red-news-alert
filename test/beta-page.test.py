from playwright.sync_api import sync_playwright
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = os.path.join(ROOT, 'extension')
MOCK = 'file://' + os.path.join(ROOT, 'test', 'mock-beta.html')

INIT = r'''
window.chrome = {
  storage: {
    onChanged: { addListener: function () {} },
    sync: { get: function (key, cb) {
      cb({ fjSettings: { enabled: true, pageTranslate: true, translate: true,
        sound: false, systemNotification: false, showStatus: true, language: 'zh', keywords: [] } });
    } },
    local: { get: function (k, cb) { cb({}); }, set: function () {} }
  },
  runtime: {
    lastError: null,
    sendMessage: function (msg, cb) { if (cb) cb({ ok: true }); },
    onMessage: { addListener: function (fn) { window.__fjListeners = fn; } }
  }
};
'''

ADD_ROW = r'''() => {
  const row = document.createElement('div');
  row.className = 'ain-row breaking fresh';
  row.innerHTML = '<div class="ain-body"><div class="ain-headline">' +
    '<span class="ain-tag ain-tag-breaking">BREAKING</span>NFP beats expectations</div>' +
    '<div class="ain-meta"><span class="ain-when">15:30</span></div></div>';
  document.getElementById('feed').prepend(row);
}'''

STATUS = r'''() => new Promise((resolve) => {
  window.__fjListeners({ type: 'FJ_GET_STATUS' }, null, resolve);
})'''

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 900, "height": 700})
    errors = []
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.add_init_script(INIT)
    pg.goto(MOCK)
    for f in ['i18n.js', 'translator.js', 'detector.js', 'content.js']:
        pg.add_script_tag(path=os.path.join(EXT, f))
    pg.wait_for_timeout(600)

    reds = pg.evaluate("""() => ['normal','brk','crit'].map(id => {
        const el = document.getElementById(id);
        return FJDetector.isRedItem(el);
    })""")
    assert reds == [False, True, True], reds
    print('beta red detection:', reds)

    headline = pg.evaluate("FJDetector.headlineOf(document.getElementById('brk'))")
    assert headline == 'US CPI MoM 0.4% vs 0.3% expected', headline
    print('beta headline:', headline)

    t = pg.evaluate("FJDetector.timeOf(document.getElementById('brk'))")
    assert t == '14:32', t

    status = pg.evaluate(STATUS)
    assert status['items'] == 3, status
    assert status['feed'] is True, status
    assert status['alerts'] == 0, status
    print('beta status:', status['items'], 'items, feed', status['feed'], 'alerts', status['alerts'])

    # After the warm-up window, a freshly inserted breaking row must alert.
    pg.wait_for_timeout(7200)
    pg.evaluate(ADD_ROW)
    pg.wait_for_timeout(1300)
    after = pg.evaluate(STATUS)
    assert after['alerts'] == 1, after
    banner = pg.locator('.banner .headline')
    assert banner.count() == 1
    print('beta live alert:', after['alerts'], 'banner:', banner.inner_text())
    assert not errors, errors
    print('beta page test passed')
    b.close()
