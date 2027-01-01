import test from 'node:test'
import assert from 'node:assert/strict'
import {destination, primary, recovery, west, entry} from '../src/components/continuity.js'

test('one failure, offline, unknown targets and recovery itself never redirect', () => {
  assert.equal(destination(primary,recovery,1,true),null)
  assert.equal(destination(primary,recovery,2,false),null)
  assert.equal(destination(primary,'https://invalid.example',2,true),null)
  assert.equal(destination(recovery,recovery,3,true),null)
})
test('two consecutive failures use the fixed entry page without forwarding credentials', () => {
  for(const origin of [undefined, recovery])
    for (const site of [primary, west]) assert.equal(destination(site,origin,2,true),entry + '/')
})
