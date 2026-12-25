import { test } from 'node:test'
import assert from 'node:assert/strict'
import { googleConfig, googleLoginUrl, consumeGoogleState } from '../src/lib/google.ts'

const origin = 'http://localhost:5173'
const callback = origin + '/authenticate'
const client = '123-xyz.apps.googleusercontent.com'

test('only an explicit Google client with the current callback enables login', () => {
  assert.equal(googleConfig(undefined, undefined, origin), null)
  assert.equal(googleConfig('<client-id>', callback, origin), null)
  assert.equal(googleConfig(client, origin + '/auth/google/callback', origin), null)
  assert.equal(googleConfig(client, 'https://example.org/authenticate', origin), null)
  assert.deepEqual(googleConfig(client, callback, origin), {client_id: client, redirect_uri: callback})
})

test('Google state is scoped to the initiating tab and can be consumed only once', () => {
  const store = new Map()
  const tab = {
    getItem: key => store.get(key),
    setItem: (key, value) => store.set(key, value),
    removeItem: key => store.delete(key),
  }
  const config = googleConfig(client, callback, origin)
  assert.equal(consumeGoogleState(null, tab), false)
  googleLoginUrl(config, tab)
  assert.equal(consumeGoogleState('bad', tab), false)
  const url = new URL(googleLoginUrl(config, tab))
  assert.equal(url.searchParams.get('redirect_uri'), callback)
  const state = url.searchParams.get('state')
  assert.ok(state)
  assert.equal(consumeGoogleState(state, tab), true)
  assert.equal(consumeGoogleState(state, tab), false)
})
