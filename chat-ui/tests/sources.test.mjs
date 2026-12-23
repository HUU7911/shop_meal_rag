import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const vite = await createServer({
  configFile: false,
  esbuild: { jsx: 'automatic' },
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
})
after(() => vite.close())
const { MessageSources } = await vite.ssrLoadModule('/src/components/MessageSources.tsx')
const render = sources => renderToStaticMarkup(createElement(MessageSources, { sources }))
const policy = { type: 'POLICY', id: 'cancel', title: 'Hủy đơn', snippet: 'Trước khi chế biến' }

test('old or malformed messages do not show a source panel', () => {
  for (const data of [null, undefined, [], '[]', [null, {}, { title: '  ' }]]) {
    assert.equal(render(data), '')
  }
})

test('the disclosure contains the original text and safe, optional links', () => {
  const html = render([{ ...policy, url: 'https://example.org/policy' }, null,
    { id: 'faq', type: 'FAQ', title: 'Cách đặt món', snippet: '<script>test()</script>' }])
  assert.match(html, /Nguồn tham khảo \(2\)/)
  assert.match(html, /Chính sách/)
  assert.match(html, /Hủy đơn/)
  assert.match(html, /Trước khi chế biến/)
  assert.match(html, /href="https:\/\/example.org\/policy"/)
  assert.match(html, /rel="noopener noreferrer"/)
  assert.match(html, /&lt;script&gt;/)
  assert.equal(html.match(/<a /g).length, 1)
})

test('bad links keep the reference as plain text', () => {
  for (const url of ['javascript:alert(1)', 'data:text/html,x', '//bad', 'https://', 'https://x:y@example.org']) {
    const html = render([{ ...policy, url }])
    assert.doesNotMatch(html, /href=/)
    assert.match(html, /Hủy đơn/)
  }
})
