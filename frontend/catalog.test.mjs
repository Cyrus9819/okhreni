import test from 'node:test'
import assert from 'node:assert/strict'
import { categories, groups, imageUrl, product, products, route, selectProducts, slug } from './src/catalog.ts'

const fixture = {id:7,category_id:83,name:'Fixture Alpha',slug:'fixture-alpha',description:'Unique phrase',
  stock:0,price_npr:20,image_url:null,is_active:true}
const items = [fixture,{...fixture,id:8,name:'Beta',price_npr:3,category_id:91},
  {...fixture,id:9,category_id:null,price_npr:10},{...fixture,id:10,is_active:false}]
const metadata = [{id:83,name:'Accessories',slug:'parallettes'},{id:91,name:'Other',slug:'accessories'}]
const ids = (group='',query='',sort='')=>selectProducts(items,metadata,group,query,sort).map(p=>p.id)

test('all six groups work with nonsequential IDs and empty categories',()=>{
  assert.equal(new Set(groups).size,6)
  for(const name of groups){
    const key=slug(name)
    assert.deepEqual(selectProducts(items,[{id:83,name,slug:key}],key,''),[fixture])
    assert.deepEqual(selectProducts(items,[],key,''),[])
  }
})
test('canonical slug wins over conflicting labels',()=>{
  assert.deepEqual(ids('accessories'),[8])
  assert.deepEqual(ids('parallettes'),[7])
  assert.deepEqual(ids('unknown'),[])
})
test('active uncategorized and out-of-stock products remain visible',()=>assert.deepEqual(ids(),[7,8,9]))
test('case insensitive trimmed name search',()=>assert.deepEqual(ids('','  bETA  '),[8]))
test('description search combines with category',()=>{
  assert.deepEqual(ids('parallettes','UNIQUE phrase'),[7])
  assert.deepEqual(ids('parallettes','beta'),[])
})
test('numeric price order preserves source order',()=>{
  assert.deepEqual(ids('','','low'),[8,9,7])
  assert.deepEqual(ids('','','high'),[7,9,8])
  assert.deepEqual(ids(),[7,8,9])
})
test('reject malformed product records and duplicate IDs',()=>{
  assert.deepEqual(products(items),items)
  for(const bad of [null,{},...Object.keys(fixture).map(key=>({...fixture,[key]:undefined})),
    {...fixture,price_npr:0.5},{...fixture,stock:-1},{...fixture,is_active:'false'}]){
    assert.throws(()=>product(bad))
    assert.throws(()=>products([bad]))
  }
  assert.throws(()=>products([fixture,fixture]))
})
test('reject malformed and duplicate categories',()=>{
  assert.deepEqual(categories(metadata),metadata)
  for(const bad of [null,[null],[{}],[...metadata,metadata[0]],[...metadata,{...metadata[0],id:5}]]){
    assert.throws(()=>categories(bad))
  }
})
test('reject invalid routes and accept category return links',()=>{
  for(const hash of ['#shop/bad','#product/0','#product/-1','#product/7/unknown','#other','#product','#shop/a/b']){
    assert.equal(route(hash).valid,false)
  }
  assert.equal(route('#product/7/parallettes').id,7)
  assert.equal(route('#shop/parallettes').group,'parallettes')
})
test('image origin is checked after URL parsing',()=>{
  const origin='https://store.invalid'
  for(const path of [null,'//other.invalid','/\t/other.invalid','/\\other.invalid','data:,x',
    'https://store.invalid.other.invalid','https://user@store.invalid','https://store.invalid:81']){
    assert.equal(imageUrl(path,origin),null)
  }
  for(const path of ['/photo',origin+'/photo']) assert.equal(imageUrl(path,origin),origin+'/photo')
})

test('product names preserve Nepali joiners and reject invisible names', async () => {
  const {readFile} = await import('node:fs/promises')
  const vectors = JSON.parse(await readFile(new URL('./product-names.json', import.meta.url), 'utf8'))
  for (const [name, expected] of vectors) {
    const row = {...fixture, name}
    if (expected === null) assert.throws(() => products([row]))
    else assert.deepEqual(products([row]), [row])
  }
})
