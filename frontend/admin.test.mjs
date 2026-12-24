import test from 'node:test'
import assert from 'node:assert/strict'
import { browser } from './browser.mjs'

test('catalogue administration in Chrome',{skip:!process.env.CHROME_BIN,timeout:35000},async t=>{
  const {send,evaluate,waitFor,origin}=await browser(t)
  await send('Page.addScriptToEvaluateOnNewDocument',{source:`
    window.confirm = () => true
    window.calls = []
    window.mode = 'customer'
    let signed=false
    let product
    window.fetch = async (url,options) => {
      const parsed=new URL(url,location.origin)
      const path=parsed.pathname.split('/api/').pop()
      const reply=(data,status=200)=>Response.json(data,{status})
      const {method,body,headers} = options
      if(options.credentials!=='include'||new Headers(headers).get('X-Admin-Session')!=='1') return reply({},403)
      if(path==='auth/login'){
        signed=mode==='admin'
        return signed?reply({remaining:600}):reply({detail:'Administrator access required'},401)
      }
      if(!signed || mode==='revoked') return reply({},401)
      if(path==='auth/admin-session') return reply({remaining:600})
      if(path==='auth/logout') { signed=false; return new Response(null,{status:204}) }
      if(path==='categories') return reply([{id:73,slug:'parallettes',name:'Parallettes'},{id:81,slug:'accessories',name:'Accessories'}])
      if(path==='admin/media') {
        if(!(body instanceof File) || mode==='bad') return reply({detail:'Invalid image'},422)
        return reply({image_url:'/media/'+(mode==='replace'?'b':'a').repeat(32)+'.webp'},201)
      }
      calls.push([method,path,parsed.search,body && JSON.parse(body)])
      if(path==='admin/products' && method==='GET'){
        while(window.mode==='hold') await new Promise(r=>setTimeout(r,10))
        return reply(product?[product]:[])
      }
      if(method==='POST' && path==='admin/products') {
        if(mode==='invalid') return reply({fields:[{location:['body','slug']}]},422)
        product={...JSON.parse(body),revision:1,stock:0,id:5,publication_issues:['description'],is_active:false}
      } else if(method!=='GET'){
        if(mode==='conflict') return reply({detail:'Product changed. Reload before retrying'},409)
        if(parsed.search!=='?expected_revision='+product.revision) return reply({},422)
        product.revision++
        if(method==='PATCH') Object.assign(product,JSON.parse(body),{publication_issues:[]})
        if(path.endsWith('/publish')) product.is_active=true
        if(path.endsWith('/unpublish')) product.is_active=false
        if(path.endsWith('/archive')) {
          product.archived_at='2026-01-01'
          return reply({message:'Product archived'})
        }
      }
      return reply(product)
    }
    window.fill=(name,value)=>{
      const input=document.querySelector('[name="'+name+'"]')
      Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input),'value').set.call(input,value)
      input.dispatchEvent(new Event(input.tagName==='SELECT'?'change':'input',{bubbles:true}))
    }
    window.pick=()=>{
      const file=document.querySelector('[type=file]')
      const data=new DataTransfer()
      data.items.add(new File(['fixture'],'fixture.png',{type:'image/png'}))
      file.files=data.files
      file.dispatchEvent(new Event('change',{bubbles:true}))
    }
  `})
  await send('Page.navigate',{url:origin+'/admin'})
  const click = async label => {
    const result=await evaluate(`[...document.querySelectorAll('button')].find(b=>b.innerText.trim()===${JSON.stringify(label)}&&!b.disabled)?.click() ?? null`)
    return result
  }
  async function widths(){
    for(const width of [320,430,768,1280,1920]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:850,deviceScaleFactor:1,mobile:width<=430})
      assert.equal(await evaluate('document.documentElement.scrollWidth'),width)
    }
  }
  await waitFor('Sign in')
  await widths()
  await evaluate("fill('email','owner@example.com');fill('password',crypto.randomUUID())")
  await click('Sign in')
  await waitFor('Administrator access required')
  await evaluate("mode='admin'")
  await click('Sign in')
  await waitFor('No products found')
  assert.equal(await evaluate('localStorage.length+sessionStorage.length'),0)
  await evaluate("mode='hold';fill('search','Bar');document.querySelector('form').requestSubmit()")
  await waitFor('Loading catalogue')
  await evaluate("mode='admin'")
  await waitFor('No products found')
  assert.match(await evaluate('calls.at(-1)[2]'),/q=Bar/)
  await click('New product')
  await waitFor('Save draft')
  assert.equal(await evaluate('document.querySelector("form").checkValidity()'),false)
  await widths()
  await evaluate("fill('name','Bar example');fill('price','42');fill('slug','bar');fill('category','73');mode='bad';pick()")
  await waitFor('Invalid image')
  await evaluate("mode='invalid';pick()")
  await waitFor('Photo uploaded')
  assert.equal(await evaluate('document.querySelector(".preview img")?.getAttribute("src")'),'/media/'+'a'.repeat(32)+'.webp')
  await click('Save draft')
  await waitFor('Check these fields')
  await evaluate("mode='admin'")
  await click('Save draft')
  await waitFor('Draft created')
  assert.equal(await evaluate("'stock' in calls.at(-1)[3]"),false)
  await waitFor('Saved publication issues')
  await evaluate("fill('description','Updated');mode='conflict'")
  await click('Save draft')
  await waitFor('Another edit was saved')
  await evaluate("mode='admin'")
  await click('Discard changes and reload')
  await waitFor('Latest version loaded')
  await evaluate("fill('description','Updated')")
  await click('Save draft')
  await waitFor('Changes saved')
  assert.deepEqual(await evaluate('calls.at(-1)[3]'),{description:'Updated'})
  await evaluate("mode='replace';pick()")
  await waitFor('Photo uploaded')
  const replacement='/media/'+'b'.repeat(32)+'.webp'
  assert.equal(await evaluate('document.querySelector(".preview img").getAttribute("src")'),replacement)
  await click('Save draft')
  await waitFor('Changes saved')
  assert.deepEqual(await evaluate('calls.at(-1)[3]'),{image_url:replacement})
  await click('Remove photo')
  await waitFor('No photo')
  await evaluate("fill('name','Bar example revised');fill('category','81');fill('price','54')")
  await click('Save draft')
  await waitFor('Changes saved')
  assert.deepEqual(await evaluate('calls.at(-1)[3]'),{
    name:'Bar example revised',category_id:81,price_npr:54,image_url:null
  })
  for(const [action,result] of [['Publish','Product published'],['Unpublish','Product unpublished'],['Archive','Product archived']]){
    await click(action)
    await waitFor(result)
  }
  await waitFor('Bar example')
  await widths()
  await evaluate("document.querySelector('li button').click()")
  await waitFor('Archived product')
  assert.equal(await evaluate('document.querySelector("fieldset").disabled'),true)
  await evaluate("mode='revoked'")
  await click('Products')
  await waitFor('Session ended')
  await evaluate("mode='admin';fill('email','owner@example.com');fill('password',crypto.randomUUID())")
  await click('Sign in')
  await waitFor('Bar example')
  await click('Sign out')
  await waitFor('Signed out.')
})
