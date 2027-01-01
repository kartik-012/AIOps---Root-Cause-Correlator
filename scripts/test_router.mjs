import {choose,primary,archive,west} from '../deploy/router/route.mjs'
import test from 'node:test'
import assert from 'node:assert/strict'

for (const [name,checks,backup,expected,alternate=false] of [
  ['normal',[true],true,primary],
  ['cold start',[false,true],true,primary],
  ['late primary',[false,false,true],true,primary],
  ['second writer',[false,false,false],true,west,true],
  ['archive unavailable',[false,false,false],false,west,true],
  ['primary outage',[false,false,false],true,archive],
  ['both unavailable',[false,false],false,null],
]) test(name, async () => {
  let wakes = 0
  const target = await choose(async url => {
    if (url === primary) return checks.shift()
    if (url === west) return alternate
    assert.equal(url,archive)
    wakes++
    return backup
  }, async () => {}, new AbortController().signal)
  assert.equal(target,expected)
  if (name === 'normal') assert.equal(wakes,0)
})
