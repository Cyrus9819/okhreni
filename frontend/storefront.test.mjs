// Run after npm run build with CHROME_BIN set to a Chromium executable.
import test from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { createServer } from 'node:http'
import { setTimeout as delay } from 'node:timers/promises'
test('production storefront in Chrome',{skip:!process.env.CHROME_BIN,timeout:25000},async t=>{
  const server = createServer((req,res)=>{
    const file = req.url==='/'?'/index.html':req.url
    if (!/^\/(index.html|assets\/[\w.-]+)$/.test(file)) return res.writeHead(404).end()
    res.setHeader('Content-Type',file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':'text/html')
    res.end(readFileSync('dist'+file))
  })
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
  t.after(()=>server.close())
  const child = spawn(process.env.CHROME_BIN,['--headless','--remote-debugging-pipe','--no-first-run',
    '--user-data-dir='+mkdtempSync(tmpdir()+'/okhreni-')],{stdio:['ignore','ignore','ignore','pipe','pipe']})
  t.after(()=>child.kill())
  let buffer='', seq=0, sessionId
  const pending = new Map()
  function send(method,params={}) {
    const id=++seq
    return new Promise((resolve,reject)=>{
      pending.set(id,{resolve,reject})
      child.stdio[3].write(JSON.stringify({method,params,id,sessionId})+'\0')
    })
  }
  child.stdio[4].setEncoding('utf8').on('data',chunk=>{
    const messages=(buffer+chunk).split('\0')
    buffer=messages.pop()
    for(const line of messages){
      const m=JSON.parse(line)
      const task=pending.get(m.id)
      if(task) {
        pending.delete(m.id)
        if(m.error) task.reject(Error(m.error.message))
        else task.resolve(m.result)
      }
    }
  })
  const {targetId}=await send('Target.createTarget',{url:'about:blank'})
  sessionId=(await send('Target.attachToTarget',{targetId,flatten:true})).sessionId
  await send('Page.enable')
  await send('Page.addScriptToEvaluateOnNewDocument',{source:`
    window.calls=[]
    const fixture={id:7,category_id:73,slug:'fixture',name:'Fixture '+ 'A'.repeat(110),
      description:'Fixture summary',stock:0,price_npr:20,is_active:true,image_url:'/missing.jpg'}
    window.fetch=async (url,options)=>{
      const path=new URL(url,location.origin).pathname.split('/api/').pop()
      calls.push([path,options.credentials,options.headers])
      while(!window.mode) await new Promise(r=>setTimeout(r,20))
      if(path==='categories'){
        if(mode==='categoryError') return Response.json([null])
        return Response.json([{name:'Parallettes',slug:'parallettes',id:73}])
      }
      if(path==='products'){
        if(mode==='error') throw Error()
        if(mode==='bad') return Response.json([null])
        return Response.json(mode==='empty'?[]:[fixture,{...fixture,id:8,category_id:null,
          name:'Second fixture',price_npr:3,image_url:null,stock:1}])
      }
      if(path==='products/6') return Response.json(null)
      if(path==='products/7'){
        if(mode==='detailError') return new Response(null,{status:500})
        return Response.json({...fixture,description:'Fresh detail',stock:3})
      }
      return new Response(null,{status:404})
    }`})
  await send('Page.navigate',{url:'http://127.0.0.1:'+server.address().port})
  const evaluate=async expression=>(await send('Runtime.evaluate',{expression,returnByValue:true})).result.value
  async function waitFor(value){
    for(let i=0;i<80;i++){
      if(await evaluate('document.body?.innerText.includes('+JSON.stringify(value)+')')) return
      await delay(50)
    }
    assert.fail(value+' missing in '+await evaluate('document.body.innerText'))
  }
  await waitFor('Loading equipment')
  async function layouts(selector){
    for(const width of [320,430,768,1280,1920]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:850,deviceScaleFactor:1,mobile:width<=430})
      assert.equal(await evaluate('document.documentElement.scrollWidth'),width,selector+' at '+width)
      assert.equal(await evaluate('document.querySelectorAll(".groups a").length'),6)
      assert.equal(await evaluate(`Array.from(document.querySelectorAll("${selector}")).some(el=>{
        const box=el.getBoundingClientRect()
        return box.width>0 && box.height>0 && box.left>=0 && box.right<=innerWidth
      })`),true)
    }
  }
  const retry=()=>evaluate("document.querySelector('#shop button').click()")
  await evaluate("window.mode='error'")
  await waitFor('couldn’t load')
  await evaluate("mode='empty'")
  await retry()
  await waitFor('No equipment')
  await send('Page.reload')
  await waitFor('Loading equipment')
  await evaluate("window.mode='categoryError'")
  await waitFor('Category information unavailable')
  await waitFor('Out of stock')
  await waitFor('Image unavailable')
  await layouts('.cards a')
  await evaluate("document.querySelectorAll('.groups a')[1].click()")
  await waitFor('Browse all equipment')
  await evaluate("mode='success'")
  await retry()
  await waitFor('Out of stock')
  assert.equal(await evaluate("document.querySelectorAll('.cards a').length"),1)
  assert.equal(await evaluate("calls.filter(([path])=>path==='products').length"),1)
  await evaluate("document.querySelector('.skip').click()")
  assert.equal(await evaluate("location.hash"),'#shop/parallettes')
  assert.equal(await evaluate("document.activeElement.id"),'shop')
  await evaluate("document.querySelector('.cards a').click()")
  await waitFor('Fresh detail')
  await waitFor('In stock')
  await waitFor('Image unavailable')
  assert.equal(await evaluate('document.activeElement.tagName'),'H1')
  await layouts('.detail')
  await evaluate("history.back()")
  await waitFor('View details')
  await evaluate("history.forward()")
  await waitFor('Fresh detail')
  assert.equal(await evaluate("calls.filter(([path])=>path==='products/7').length"),2)
  await evaluate("document.querySelector('#shop a').click()")
  await waitFor('View details')
  await evaluate("location.hash='shop/invalid'")
  await waitFor('Page unavailable')
  await evaluate("location.hash='product/99'")
  await waitFor('Product unavailable')
  await evaluate("location.hash='product/6'")
  await waitFor('Couldn’t load this product')
  await evaluate("location.hash='product/99'")
  await waitFor('Product unavailable')
  await evaluate("mode='detailError'; location.hash='product/7'")
  await waitFor('Couldn’t load this product')
  await evaluate("mode='success'")
  await retry()
  await waitFor('Fresh detail')
  assert.equal(await evaluate("calls.every(([,credentials,headers])=>credentials==='omit' && !headers)"),true)
  await evaluate("location.hash='shop'")
  await waitFor('View details')
  await send('Page.reload')
  await waitFor('Loading equipment')
  await evaluate("window.mode='bad'")
  await waitFor('couldn’t load')
})
