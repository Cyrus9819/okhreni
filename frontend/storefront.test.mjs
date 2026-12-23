// Run after npm run build with CHROME_BIN set to a Chromium executable.
import test from 'node:test'
import assert from 'node:assert/strict'
import { browser } from './browser.mjs'
test('production storefront in Chrome',{skip:!process.env.CHROME_BIN,timeout:25000},async t=>{
  const {send,evaluate,waitFor,origin}=await browser(t)
  await send('Page.addScriptToEvaluateOnNewDocument',{source:`
    window.calls=[]
    const fixture={id:7,category_id:73,slug:'demo05-fixture',name:'Fixture '+ 'A'.repeat(110)+' (Demo)',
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
          name:'Second fixture',price_npr:3,image_url:'/media/'+'a'.repeat(32)+'.webp',stock:1}])
      }
      if(path==='products/6') return Response.json(null)
      if(path==='products/7'){
        if(mode==='detailError') return new Response(null,{status:500})
        return Response.json({...fixture,description:'Fresh detail. Provisional demo only. Photo, price and stock are illustrative. Not for sale.',stock:3})
      }
      return new Response(null,{status:404})
    }`})
  await send('Page.navigate',{url:origin})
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
  await waitFor('Our first collection')
  await layouts('.cta')
  await evaluate("document.querySelector('[aria-label=\"Next highlight\"]').click()")
  await waitFor('Explore gymnastics')
  await evaluate("document.querySelector('[aria-label=\"Search catalogue\"]').click()")
  assert.equal(await evaluate("document.querySelectorAll('dialog[open] a').length"),6)
  await evaluate("document.querySelector('dialog a').click()")
  await waitFor('Browse other categories')
  assert.equal(await evaluate('location.hash'),'#shop/pull-up-equipment')
  await evaluate("location.hash='home'")
  await send('Page.reload')
  await waitFor('Loading equipment')
  await evaluate("window.mode='categoryError'")
  await waitFor('Category information unavailable')
  await waitFor('Out of stock')
  await waitFor('Image unavailable')
  await layouts('.cards a')
  assert.equal(await evaluate("document.querySelector('.bag').hash"),'#cart')
  await send('Runtime.evaluate',{expression:"document.querySelector('.cards img').decode()",awaitPromise:true})
  assert.equal(await evaluate("document.querySelector('.cards img')?.naturalWidth"),1)
  await evaluate("document.querySelectorAll('.groups a')[1].click()")
  await waitFor('Browse all equipment')
  await evaluate("mode='success'")
  await retry()
  await waitFor('Out of stock')
  assert.doesNotMatch(await evaluate("document.body.innerText"), /\bdemo\b/i)
  assert.equal(await evaluate("document.querySelectorAll('.cards a').length"),1)
  assert.equal(await evaluate("calls.filter(([path])=>path==='products').length"),1)
  await evaluate("document.querySelector('.skip').click()")
  assert.equal(await evaluate("location.hash"),'#shop/parallettes')
  assert.equal(await evaluate("document.activeElement.id"),'shop')
  await evaluate("document.querySelector('.cards a').click()")
  await waitFor('Fresh detail')
  await waitFor('Photo, price and stock are illustrative. Not for sale.')
  assert.doesNotMatch(await evaluate("document.body.innerText"), /\bdemo\b/i)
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
