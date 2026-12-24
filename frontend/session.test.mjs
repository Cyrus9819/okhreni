import test from 'node:test'
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {randomUUID} from 'node:crypto'
import {once} from 'node:events'
import {setTimeout as delay} from 'node:timers/promises'
import {browser} from './browser.mjs'

test('admin session across reload, activity, sections, two tabs and logout',
  {skip:!process.env.CHROME_BIN,timeout:45000},async t=>{
  const {origin,send,evaluate}=await browser(t)
  const password=randomUUID()
  const child=spawn(process.env.TEST_PYTHON || '../backend/.venv/bin/python',['../backend/tests/browser_api.py',origin],
    {stdio:['pipe','pipe','inherit'],env:{PATH:process.env.PATH}})
  t.after(()=>child.kill())
  child.stdin.end(password+'\n')
  const port=Number((await once(child.stdout,'data'))[0].toString())
  const source=`
    const original=window.fetch
    window.activity=0
    window.fetch=(url,options)=>{
      const path=new URL(url,location.origin)
      if(path.pathname.endsWith('/admin-session') && options.method==='POST'){
        activity++
        if(window.offline) return Promise.reject(new TypeError('offline'))
      }
      return original('http://127.0.0.1:${port}'+path.pathname+path.search,options)
    }`
  async function open(tab) {
    await send('Page.enable',{},tab)
    await send('Page.addScriptToEvaluateOnNewDocument',{source},tab)
    await send('Page.navigate',{url:origin+'/admin'},tab)
  }
  async function ready(selector,tab){
    for(let i=0;i<100;i++){
      const r=await send('Runtime.evaluate',{expression:'!!document.querySelector('+JSON.stringify(selector)+')'},tab)
      if(r.result.value)return
      await delay(50)
    }
    assert.fail('Missing '+selector)
  }
  async function reload(selector){
    await evaluate('window.beforeReload=true')
    await send('Page.reload')
    for(let i=0;i<100&&await evaluate('window.beforeReload');i++) await delay(30)
    await ready(selector)
    assert.equal(await evaluate('window.activity'),0)
  }
  await open()
  await ready('.login input')
  await evaluate(`document.querySelector('[name=email]').value='operator@example.com'
    document.querySelector('[name=password]').value=${JSON.stringify(password)}
    document.querySelector('form').requestSubmit()`)
  await ready('li button')
  await reload('li button')
  await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Control'})
  await send('Input.dispatchKeyEvent',{type:'keyDown',key:'r',modifiers:2})
  assert.equal(await evaluate('window.activity'),0)
  // Passive events, synthetic interactions and repeated background reads
  // must not call the renewal endpoint, including after reconnect.
  await evaluate(`for(const name of ['focus','online','pageshow','pointerdown','keydown']){
    window.dispatchEvent(new Event(name))
  }
  document.dispatchEvent(new Event('visibilitychange'))
  for(let i=0;i<3;i++) fetch('/api/admin/summary',{method:'GET',credentials:'include',headers:{'X-Admin-Session':'1'}})`)
  await send('Input.dispatchKeyEvent',{type:'keyDown',key:'a',autoRepeat:true})
  await delay(300)
  assert.equal(await evaluate('window.activity'),0)
  await evaluate('window.offline=true')
  await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',windowsVirtualKeyCode:9})
  await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',windowsVirtualKeyCode:9})
  assert.equal(await evaluate('window.activity'),1)
  await ready('.dashboard [role=alert]')
  await evaluate("window.offline=false;window.dispatchEvent(new Event('online'))")
  await delay(1100)
  await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab'})
  await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab'})
  assert.equal(await evaluate('window.activity'),2)
  assert.equal(await evaluate('!!document.querySelector(".dashboard [role=alert]")'),false)
  for(const [index,selector] of [[1,'.stock-out'],[2,'.metrics article']]){
    await evaluate('document.querySelectorAll(".sections button")['+index+'].click()')
    await ready(selector)
    await reload(selector)
  }
  const {targetId}=await send('Target.createTarget',{url:'about:blank'})
  const {sessionId}=await send('Target.attachToTarget',{targetId,flatten:true})
  await open(sessionId)
  await ready('li button',sessionId)
  await send('Runtime.evaluate',{expression:'document.querySelector("header button").click()'},sessionId)
  await ready('.login input',sessionId)
  await ready('.login input')
  await reload('.login input')
})
