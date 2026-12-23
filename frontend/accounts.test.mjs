import test from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { once } from 'node:events'
import { setTimeout as delay } from 'node:timers/promises'
import { browser } from './browser.mjs'

test('customer accounts and inventory with isolated FastAPI',{skip:!process.env.CHROME_BIN,timeout:60000},async t=>{
  const {send,evaluate,waitFor,origin}=await browser(t)
  const admin=randomUUID()
  const child=spawn(process.env.TEST_PYTHON || '../backend/.venv/bin/python',['../backend/tests/browser_api.py',origin],
    {stdio:['pipe','pipe','inherit'],env:{PATH:process.env.PATH}})
  t.after(()=>child.kill())
  child.stdin.end(admin+'\n')
  const port=Number((await once(child.stdout,'data'))[0].toString())
  assert.ok(port>0 && port<65536)
  await send('Page.addScriptToEvaluateOnNewDocument',{source:`
    const original=window.fetch
    window.errors=[]
    window.addEventListener('error',()=>errors.push('error'))
    window.addEventListener('unhandledrejection',()=>errors.push('rejection'))
    window.fetch=(url,options)=>{
      const path=new URL(url,location.origin)
      if(window.expire) options.headers.set('Authorization','Bearer expired')
      return original('http://127.0.0.1:${port}'+path.pathname+path.search,options)
    }
    window.confirm=()=>window.approved
  `})
  async function click(label) {
    const code=`[...document.querySelectorAll('button')].find(b=>b.innerText.trim()===${JSON.stringify(label)} && !b.disabled)`
    for(let n=0;n<60;n++){
      if(await evaluate('Boolean('+code+')')) return evaluate(code+'.click()')
      await delay(50)
    }
    assert.fail('Missing enabled '+label)
  }
  async function fill(fields){
    assert.equal(await evaluate(`(()=> {
      for(const [key,value] of Object.entries(${JSON.stringify(fields)})){
        const input=document.querySelector('[name="'+key+'"]')
        if(!input) return false
        input.value=value
      }
      return true
    })()`),true)
  }
  async function eventually(expression){
    for(let i=0;i<100;i++){
      if(await evaluate(expression)) return
      await delay(50)
    }
    assert.fail('Condition not reached: '+expression)
  }
  async function widths(){
    for(const width of [320,430,768,1280,1920]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:850,deviceScaleFactor:1,mobile:width<=430})
      assert.equal(await evaluate('document.documentElement.scrollWidth'),width)
    }
    assert.deepEqual(await evaluate('errors'),[])
    assert.equal(await evaluate('localStorage.length+sessionStorage.length'),0)
  }
  await send('Page.navigate',{url:origin+'/account'})
  await waitFor('Sign in')
  await click('Create account')
  await waitFor('Register')
  const email='buyer@example.com',password=randomUUID()
  await fill({full_name:'Customer One',email,password,confirm:'mismatch'})
  await click('Register')
  await waitFor('Passwords do not match')
  await fill({confirm:password})
  await widths()
  await click('Register')
  await waitFor('Save profile')
  await fill({full_name:'Updated name'})
  await click('Save profile')
  await waitFor('Profile saved.')
  await waitFor('Updated name')
  await widths()
  await click('Saved addresses')
  await waitFor('No saved addresses')
  for(const recipient of ['First person','Second person']){
    await click('Add address')
    await waitFor('Save address')
    await fill({recipient,phone:'9812345678',province:'Bagmati',district:'Kathmandu',municipality:'Kathmandu',ward:1,locality:'Test locality'})
    await widths()
    await click('Save address')
    await waitFor(recipient)
  }
  await click('Make default')
  await eventually(`document.querySelector('article h2')?.innerText==='Second person'`)
  assert.equal(await evaluate('document.querySelector("article h2").innerText'),'Second person')
  await click('Edit')
  await waitFor('Save address')
  await fill({locality:'Changed locality'})
  await click('Save address')
  await waitFor('Changed locality')
  await evaluate('approved=true')
  await click('Delete')
  await eventually(`document.querySelectorAll('article').length===1 && document.querySelector('article h2')?.innerText==='First person'`)
  assert.equal(await evaluate('document.querySelectorAll("article").length'),1)
  await click('Order history')
  await waitFor('No orders yet')
  await click('Password')
  await waitFor('Change password')
  const replacement=randomUUID()
  await fill({current_password:password,password:replacement,confirm:replacement})
  await click('Change password')
  await waitFor('Password changed')
  async function login(email,password){
    await waitFor('Sign in')
    await fill({email,password})
    await click('Sign in')
  }
  await login(email,replacement)
  await waitFor('Updated name')
  await click('Sign out')
  await waitFor('Signed out on all devices')
  assert.doesNotMatch(await evaluate('document.body.innerText'),/Updated name/)
  await login(email,replacement)
  await waitFor('Updated name')
  await evaluate('expire=true')
  await click('Saved addresses')
  await waitFor('Session ended')
  assert.doesNotMatch(await evaluate('document.body.innerText'),/Updated name|First person/)
  await widths()
  await evaluate('expire=false')
  await click('Create account')
  await waitFor('Register')
  const second=randomUUID()
  await fill({full_name:'Another customer',email:'another@example.com',password:second,confirm:second})
  await click('Register')
  await waitFor('Another customer')
  await click('Saved addresses')
  await waitFor('No saved addresses')
  assert.doesNotMatch(await evaluate('document.body.innerText'),/Updated name|First person/)
  await click('Sign out')
  await waitFor('Signed out on all devices')
  await send('Page.navigate',{url:origin+'/admin'})
  await eventually(`document.querySelector('small')?.textContent.includes('Catalogue administration')`)
  await login('operator@example.com',admin)
  await click('Inventory')
  await eventually("document.querySelector('li .status')?.innerText==='Out of stock'")
  await widths()
  await evaluate("document.querySelector('li button').click()")
  await waitFor('No movements found')
  await widths()
  await fill({quantity:3})
  await click('Review adjustment')
  assert.equal(await evaluate("document.querySelector('[name=reason]').validity.valueMissing"),true)
  await fill({reason:'Browser correction'})
  await click('Review adjustment')
  await waitFor('No movements found')
  await evaluate('approved=true')
  await click('Review adjustment')
  await waitFor('Stock adjusted from 0 to 3')
  await eventually("document.querySelector('li .status')?.innerText==='Low stock'")
  await click('Movement history')
  await waitFor('Browser correction')
  await widths()
  await click('Back to inventory')
  await eventually("document.querySelector('li .status')?.innerText==='Low stock'")
  await evaluate("document.querySelector('li button').click()")
  await waitFor('Save threshold')
  await evaluate("document.querySelectorAll('[name=quantity]')[1].value='1'")
  await click('Save threshold')
  await eventually("document.querySelector('li .status')?.innerText==='In stock'")
  await click('Sign out')
  await waitFor('Signed out.')
})
