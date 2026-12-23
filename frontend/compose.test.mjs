import test from 'node:test'
import assert from 'node:assert/strict'
import { setTimeout as delay } from 'node:timers/promises'
import { browser } from './browser.mjs'

test('Compose serves branded storefront, local photos and proxied product media', {
  skip: !process.env.CHROME_BIN || process.env.TEST_COMPOSE !== '1', timeout:45000
},async t=>{
  const {send,evaluate,waitFor}=await browser(t)
  const origin='http://localhost:5173'
  await send('Page.addScriptToEvaluateOnNewDocument',{source:`
    window.failures=[]
    window.addEventListener('error',e=>failures.push(e.target.tagName||'script'),true)
    window.addEventListener('unhandledrejection',()=>failures.push('promise'))
    console.error=()=>failures.push('console')
  `})
  async function check(){
    assert.deepEqual(await evaluate('failures'),[])
    assert.deepEqual(await evaluate("performance.getEntriesByType('resource').filter(r=>r.responseStatus>=400).map(r=>new URL(r.name).pathname)"),[])
  }
  await send('Page.navigate',{url:origin+'/#shop'})
  await waitFor('results')
  const rows=await (await fetch('http://localhost:8000/api/products')).json()
  assert.ok(rows.length)
  assert.equal(await evaluate("document.querySelectorAll('.cards a').length"),rows.length)
  assert.equal(await evaluate("document.querySelectorAll('.groups img').length"),6)
  assert.equal(await evaluate("getComputedStyle(document.documentElement).backgroundColor"),'rgb(250, 247, 240)')
  assert.equal(await evaluate("document.querySelector('.hero img').naturalWidth>0"),true)
  for (const width of [1280,430]){
    await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<600})
    await delay(350)
    assert.equal(await evaluate('document.documentElement.scrollWidth'),width)
    const images=await send('Runtime.evaluate',{expression:`Promise.all(Array.from(document.images,async img=>{
      img.loading='eager'
      await img.decode()
      return new URL(img.currentSrc).pathname
    }))`,awaitPromise:true,returnByValue:true})
    assert.deepEqual(images.result.value?.filter(p=>p.startsWith('/media/')).sort(),rows.map(p=>p.image_url).sort())
    await check()
  }
  for(const route of ['/account','/admin']){
    await send('Page.navigate',{url:origin+route})
    await waitFor('Sign in')
    assert.match(await evaluate("getComputedStyle(document.querySelector('.landscape')).backgroundImage"),/annapurna/)
    await delay(250)
    await check()
    // Only the public catalogue is live. Intercept every protected call before
    // submitting anything, including login, on older development databases.
    const item=rows.find(p=>p.stock>0)
    if(!item) continue
    await evaluate(`(()=>{
      const product=${JSON.stringify(item)}
      const user={role:${JSON.stringify(route==='/admin'?'admin':'customer')},full_name:'Browser fixture',email:'test@example.com'}
      const token='fixture.'+btoa(JSON.stringify({exp:Date.now()/1000+300}))+'.fixture'
      const line={...product,product_id:product.id,quantity:1,available:product.stock,line_total_npr:product.price_npr}
      const cart={items:[line],subtotal_npr:product.price_npr,server_time:100}
      const responses={
        '/api/auth/login':{user,access_token:token},
        '/api/categories':[],
        '/api/admin/products':[product],
        '/api/admin/inventory':[{...product,status:'in',publication:'published',available:product.stock,low_stock_threshold:5}],
        '/api/customer/profile':user,
        '/api/cart':cart,
        '/api/cart/checkout':{...cart,reservation_id:1,expires:400},
        '/api/customer/addresses':[]
      }
      window.fetch=async url=>Response.json(responses[new URL(url,location.origin).pathname]??null)
      document.querySelector('[name=email]').value=user.email
      document.querySelector('[name=password]').value=crypto.randomUUID()
      document.querySelector('form').requestSubmit()
    })()`)
    const click=label=>evaluate(`[...document.querySelectorAll('button')].find(b=>b.textContent.trim()===${JSON.stringify(label)}).click()`)
    if(route==='/admin'){
      await waitFor(item.name)
      await click('Inventory')
      await waitFor('on hand')
    } else {
      await waitFor('Cart (1)')
      await click('Cart (1)')
      await waitFor('Begin checkout')
      await click('Begin checkout')
      await waitFor('Delivery in Nepal')
    }
    await delay(200)
    await check()
  }
})
