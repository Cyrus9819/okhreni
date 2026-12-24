import { useEffect, useState } from 'react'
import { Archive, ArrowLeft, ImageOff, Upload } from 'lucide-react'
import { groups, slug } from '../catalog'
import type { Category } from '../types'
import { Conflict, message, type Action, type Client, type Fields, type Item } from './client'

export function Photo({src}:{src:string|null}) {
  const [failed, setFailed] = useState('')
  const safe = src && /^\/media\/(?:[\w-]+\/)*[\w-]+\.(?:jpe?g|webp|png|avif)$/.test(src)
  return safe && failed!==src ? <img alt="Product photograph" src={src} onError={()=>setFailed(src)}/>
    : <span className="missing"><ImageOff/>{src?'Image unavailable':'No photo'}</span>
}

export function Status({item}:{item: Item|null}) {
  const status = item?.archived_at?'Archived':item?.is_active?'Published':'Draft'
  return <span className={'status '+status}>{status}</span>
}

function values(item: Item | null) {
  return {
    name:item?.name ?? '', slug:item?.slug ?? '', description:item?.description ?? '',
    category_id:item?.category_id ?? null, price_npr:item?.price_npr.toString() ?? '',
    image_url:item?.image_url ?? null,
  }
}

type Props = {api:Client; initial:Item|null; categories:Category[]; back:(result?:string)=>void}

export function Editor({api,initial,categories,back}:Props) {
  const [item,setItem] = useState(initial)
  const [fields,setFields] = useState(values(initial))
  const [busy,setBusy] = useState('')
  const [success,setSuccess] = useState('')
  const [error,setError] = useState('')
  const [conflict,setConflict] = useState(false)
  const archived = !!item?.archived_at
  const previous = values(item)
  const dirty = JSON.stringify(previous)!==JSON.stringify(fields)
  const categoriesForEdit = categories.filter(c=>groups.some(g=>slug(g)===c.slug))
  const category = categories.find(c=>c.id===fields.category_id)
  useEffect(()=>{ document.querySelector('h1')?.focus() },[])
  useEffect(()=>{
    if (!dirty) return
    function warn(event:BeforeUnloadEvent){event.preventDefault()}
    window.addEventListener('beforeunload',warn)
    return ()=>window.removeEventListener('beforeunload',warn)
  },[dirty])

  function change(patch:Partial<typeof fields>) {
    setFields({...fields,...patch})
    setSuccess('')
  }

  function loaded(result:Item, notice:string) {
    setItem(result)
    setFields(values(result))
    setSuccess(notice)
    setConflict(false)
  }

  async function run(label:string, operation:()=>Promise<void>) {
    setBusy(label)
    setError('')
    setSuccess('')
    try { await operation() }
    catch (err) {
      setError(message(err))
      if (err instanceof Conflict) setConflict(true)
    } finally { setBusy('') }
  }

  async function save() {
    const data: Fields = {...fields,price_npr:Number(fields.price_npr)}
    if (!item) return loaded(await api.create(data),'Draft created.')
    const changes = Object.fromEntries(Object.entries(data).filter(([key,value])=>item[key as keyof Fields]!==value))
    loaded(await api.edit(item,changes),'Changes saved.')
  }

  function transition(action:Action) {
    if (!item || (action==='archive' && !confirm('Archive this product? It will be hidden and permanently locked.'))) return
    void run('Updating product…', async ()=>{
      const result = await api.transition(item,action)
      if ('message' in result) return back('Product archived.')
      loaded(result,action==='publish'?'Product published.':'Product unpublished.')
    })
  }

  return <>
    <button className="quiet" disabled={!!busy} onClick={()=>{
      if (!dirty || confirm('Discard unsaved changes?')) back()
    }}><ArrowLeft/>Products</button>
    <div className="split"><h1 tabIndex={-1}>{archived?'Archived product':item?'Edit product':'New product'}</h1>
      <Status item={item}/></div>
    <form data-unsaved={dirty} onSubmit={e=>{e.preventDefault(); if (!busy && !archived && !conflict && dirty) void run('Saving…',save)}}>
      <div className="editor">
        <fieldset className="panel" disabled={archived || !!busy}>
          <h2>Product details</h2>
          <label>Name<input required name="name" minLength={2} maxLength={160} value={fields.name} onChange={e=>change({name:e.target.value})}/></label>
          <label>Slug<input required name="slug" minLength={2} maxLength={180} pattern="[a-z0-9]+(-[a-z0-9]+)*"
            title="Use lowercase letters, digits and single hyphens" value={fields.slug} onChange={e=>change({slug:e.target.value})}/>
            <span className="sub">Use lowercase letters, digits and single hyphens.</span></label>
          <label>Category<select name="category" value={fields.category_id ?? ''} onChange={e=>change({category_id:e.target.value?Number(e.target.value):null})}>
            <option value="">Unassigned</option>
            {fields.category_id!==null && !categoriesForEdit.some(c=>c.id===fields.category_id) &&
              <option disabled value={fields.category_id}>{category?.name || 'Legacy category'}</option>}
            {categoriesForEdit.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
          </select></label>
          <label>Price (NPR)<input required type="number" name="price" min={1} max={2147483647} step={1} value={fields.price_npr}
            onChange={e=>change({price_npr:e.target.value})}/></label>
          <label>Description<textarea name="description" rows={7} maxLength={10000} value={fields.description} onChange={e=>change({description:e.target.value})}/></label>
        </fieldset>
        <div className="panel preview">
          <small>Product preview</small>
          <Photo src={fields.image_url}/>
          {!archived && <>
            <label className="upload"><Upload/>Choose photo
              <input disabled={!!busy} type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>{
                const file = e.target.files?.[0]
                e.target.value=''
                if (file) void run('Uploading photo…',async ()=>{
                  change({image_url:await api.upload(file)})
                  setSuccess('Photo uploaded. Save to assign it to the product.')
                })
              }}/>
            </label>
            {fields.image_url && <button type="button" className="quiet" disabled={!!busy} onClick={()=>change({image_url:null})}>Remove photo</button>}
            <p className="sub">JPEG, PNG or WebP · 5 MiB and 16 MP maximum</p>
          </>}
          <h2>{fields.name || 'Product name'}</h2>
          <strong>{fields.price_npr && 'NPR '+Number(fields.price_npr).toLocaleString('en-IN')}</strong>
          <p>{fields.description}</p>
        </div>
      </div>
      {item && <p>#{item.id} · Revision {item.revision} · Stock {item.stock}
        {!!item.publication_issues.length && <span className="issues">Saved publication issues — {item.publication_issues.join(', ')}</span>}</p>}
      {dirty && <p>Unsaved changes. Save before changing publication status.</p>}
      {(busy || success) && <p role="status">{busy || success}</p>}
      {error && <p role="alert">{error}</p>}
      {conflict && item && <button type="button" disabled={!!busy} onClick={()=>void run('Loading…',async ()=>{
        loaded(await api.detail(item.id,new AbortController().signal),'Latest version loaded.')
      })}>Discard changes and reload</button>}
      {!archived && !conflict && <div className="actions">
        <button disabled={!!busy || !dirty}>{item?.is_active?'Save changes':'Save draft'}</button>
        {item && <>
          <button className="outline" type="button" disabled={!!busy || dirty}
            onClick={()=>transition(item.is_active?'unpublish':'publish')}>{item.is_active?'Unpublish':'Publish'}</button>
          <button className="quiet" type="button" disabled={!!busy || dirty} onClick={()=>transition('archive')}><Archive/>Archive</button>
        </>}
      </div>}
    </form>
  </>
}
