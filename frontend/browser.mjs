import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { createServer } from 'node:http'
import { setTimeout as delay } from 'node:timers/promises'
export async function browser(t) {
  const server = createServer((req,res)=>{
    // A tiny test-only pixel for the admin preview.
    if (['a','b'].some(id=>req.url==='/media/'+id.repeat(32)+'.webp')) {
      res.setHeader('Content-Type','image/webp')
      return res.end(Buffer.from('UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA','base64'))
    }
    const file = (req.url==='/' || req.url==='/admin' || req.url==='/account')?'/index.html':req.url
    if (!/^\/(index.html|assets\/[\w.-]+)$/.test(file)) return res.writeHead(404).end()
    res.setHeader('Content-Type',file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':file.endsWith('.webp')?'image/webp':'text/html')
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
  const evaluate=async expression=>(await send('Runtime.evaluate',{expression,returnByValue:true})).result.value
  async function waitFor(value){
    for(let i=0;i<80;i++){
      if(await evaluate('document.body?.innerText.includes('+JSON.stringify(value)+')')) return
      await delay(50)
    }
    assert.fail(value+' missing in '+await evaluate('document.body.innerText'))
  }
  return {send,evaluate,waitFor,origin:'http://127.0.0.1:'+server.address().port}
}
