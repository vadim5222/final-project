import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import { setTimeout as delay } from 'node:timers/promises'
import { JSDOM } from 'jsdom'

async function waitFor(predicate, message) {
  const end = Date.now() + 6000
  while (!predicate() && Date.now() < end) await delay(25)
  assert.ok(predicate(), message)
}

test('React displays the live Django status and opens the team catalog', async (t) => {
  const html = await readFile(new URL('../dist/index.html', import.meta.url), 'utf8')
  const dom = new JSDOM(html, { url: 'http://127.0.0.1:5173/' })
  t.after(() => dom.window.close())
  globalThis.window = dom.window
  globalThis.document = window.document
  globalThis.history = window.history
  globalThis.location = window.location
  globalThis.MutationObserver = window.MutationObserver

  const entry = document.querySelector('script[type="module"]').getAttribute('src')
  await import(new URL('../dist' + entry, import.meta.url))

  await waitFor(() => document.querySelector('.health')?.textContent === 'API подключён',
    'Start Django and check VITE_API_URL')
  document.querySelector('.format.team').click()
  await waitFor(() => document.querySelector('h1')?.textContent === 'Командные турниры',
    'The team catalog did not render')
  assert.equal(location.search, '?format=team')
})
