import { CartLink } from './GuestCart'
import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, ArrowUp, MapPin, Menu, Search, X } from 'lucide-react'
import { groups, selectProducts, slug } from './catalog'
import type { Product } from './types'
import strength from './photography/strength.webp'
import mobile from './photography/strength-small.webp'
import pull from './photography/pull-up.webp'
import balance from './photography/balance.webp'
import dip from './photography/dip.webp'
import resistance from './photography/resistance.webp'
import rings from './photography/rings.webp'
import chalk from './photography/chalk.webp'
import mountains from './photography/annapurna.webp'

const categoryPhotos: Record<typeof groups[number],string> = {
  'Pull-up equipment':pull, Parallettes:balance, 'Dip equipment':dip,
  'Resistance training':resistance, 'Gymnastics equipment':rings, Accessories:chalk
}

function Wordmark() {
  return <a href="#home" className="wordmark" aria-label="OKHRENI home">
    <svg aria-hidden="true" viewBox="0 0 52 38" fill="currentColor">
      <path d="M0 34 17 9l5 7-3 5-2-3L6 34zm12 0L33 2l19 32H39L29 19l4-5 9 14L33 11 18 34zm11 0 6-9 6 9z"/>
    </svg>OKHRENI
  </a>
}

type SearchProps = { products:Product[]; state:'loading'|'error'|'ready' }

function ProductSearch({ products, state }: SearchProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [term,setTerm] = useState('')
  const categories = groups.filter(g=>g.toLowerCase().includes(term.trim().toLowerCase()))
  const matches = selectProducts(products, [], '', term)
  return <>
    <button aria-label="Search catalogue" onClick={()=>dialog.current?.showModal()}><Search/></button>
    <dialog ref={dialog} aria-label="Search catalogue" onClose={()=>setTerm('')}>
      <div className="row">
        <label><Search size={18}/><input type="search" aria-label="Find equipment" placeholder="Search equipment"
          autoFocus value={term} onChange={e=>setTerm(e.target.value)}/></label>
        <button aria-label="Close search" onClick={()=>dialog.current?.close()}><X/></button>
      </div>
      <div onClick={e=>{if ((e.target as Element).closest('a')) dialog.current?.close()}}>
        {categories.map(g=><a key={g} href={'#shop/'+slug(g)}>{g}<ArrowRight size={17}/></a>)}
        {matches.map(p=><a key={p.id} href={'#product/'+p.id}>{p.name}<ArrowRight size={17}/></a>)}
        {state==='error' ? <a href="#shop">Catalogue unavailable. Go to collection to retry.</a>
          : state==='loading' ? <p>Searching…</p>
          : !matches.length && !categories.length && <p role="status">No matches. Try another search.</p>}
      </div>
    </dialog>
  </>
}

export function Header({ target, ...search }: SearchProps & {target:string}) {
  const [open,setOpen] = useState(false)
  const toggle = useRef<HTMLButtonElement>(null)
  useEffect(()=>setOpen(false),[target])
  useEffect(()=>{
    if (open) document.querySelector<HTMLAnchorElement>('#navigation a')?.focus()
  },[open])
  return <header id="home" tabIndex={-1} onKeyDown={e=>{
    if (open && e.key==='Escape') {setOpen(false); toggle.current?.focus()}
  }} onBlur={e=>{if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false)}}>
    <Wordmark/>
    <nav id="navigation" aria-label="Main" className={open?'expanded':''} onClick={()=>setOpen(false)}>
      <a href="#home" aria-current={target==='home'?'page':undefined}>Home</a>
      <a href="#shop" aria-current={target==='shop'?'page':undefined}>Shop all</a>
      <a href="#categories" aria-current={target==='categories'?'page':undefined}>Categories</a>
      <a href="#story" aria-current={target==='story'?'page':undefined}>Our story</a>
      <a href="/account">Account</a>
    </nav>
    <div className="tools">
      <ProductSearch {...search}/><CartLink/>
      <span><MapPin size={17}/> Nepal <b>/</b> NPR</span>
      <button ref={toggle} className="toggle" aria-controls="navigation" aria-expanded={open}
        aria-label={open?'Close navigation':'Open navigation'} onClick={()=>setOpen(!open)}>{open?<X/>:<Menu/>}</button>
    </div>
  </header>
}

const slides = [
  {photo:strength, alt:'Athlete practising calisthenics outdoors', title:'Strength in', accent:'every rep.',
    text:'Calisthenics equipment for bodyweight training in Nepal.', cta:'Explore equipment', link:'#categories'},
  {photo:rings, alt:'Gymnast supporting himself on the rings', title:'Control in', accent:'midair.',
    text:'From a steady support hold to a full lever, explore training on rings.', cta:'Explore gymnastics', link:'#shop/gymnastics-equipment'},
  {photo:chalk, alt:'Gymnast chalking hands before a set', title:'Before the', accent:'first set.',
    text:'A closer look at the small details of a training routine.', cta:'Explore accessories', link:'#shop/accessories'}
]

export function Hero() {
  const [index,setIndex] = useState(0)
  const slide = slides[index]
  return <section className="hero" aria-label="Training highlights" aria-roledescription="carousel">
    <picture key={slide.photo}>
      {index===0 && <source media="(max-width: 700px)" srcSet={mobile}/>}
      <img src={slide.photo} alt={slide.alt} fetchPriority="high"/>
    </picture>
    <div className="intro" aria-live="polite" aria-atomic="true">
      <small>Calisthenics <span aria-hidden="true"/> Nepal</small>
      <h1>{slide.title}<br/><em>{slide.accent}</em></h1>
      <p>{slide.text}</p>
      <a className="cta" href={slide.link}>{slide.cta} <ArrowRight size={20}/></a>
    </div>
    <div className="controls">
      <span aria-hidden="true">0{index+1}<i><b style={{width:(index+1)*100/slides.length+'%'}}/></i>0{slides.length}</span>
      <button aria-label="Previous highlight" onClick={()=>setIndex((index+slides.length-1)%slides.length)}><ArrowLeft/></button>
      <button aria-label="Next highlight" onClick={()=>setIndex((index+1)%slides.length)}><ArrowRight/></button>
    </div>
  </section>
}

export function Categories({ group }: { group:string }) {
  return <section tabIndex={-1} id="categories" className="wrap">
    <div className="row"><h2>Shop by category</h2><a className="text-link" href="#shop">View all <ArrowRight size={18}/></a></div>
    <div className="groups">{groups.map(name =>
      <a key={name} href={'#shop/'+slug(name)} aria-current={group===slug(name) ? 'true' : undefined}>
        <img src={categoryPhotos[name]} alt="" loading="lazy"/>
        <span>{name}</span>
      </a>)}</div>
  </section>
}

export function Story() {
  return <section id="story" tabIndex={-1}>
    <img src={mountains} loading="lazy" alt="Daybreak over the Annapurna range in Nepal"/>
    <div>
      <small>Our story</small><h2>Rooted in Nepal.</h2>
      <p>A bar at the park. A pair of rings. A little room at home. The appeal of calisthenics is how much you can do with so little.</p>
      <p>That’s where OKHRENI starts. We’re building a collection for people in Nepal who train with their own bodyweight, from the first hang to a controlled pull-up.</p>
      <a href="#categories" className="text-link">Explore the categories <ArrowRight size={18}/></a>
    </div>
  </section>
}

export function Footer() {
  return <footer>
    <div className="row"><Wordmark/><a href="#home">Back to top <ArrowUp size={16}/></a></div>
    <div className="foot-links">
      <div><h3>Explore</h3><a href="#categories">Categories</a><a href="#shop">All equipment</a><a href="#story">Our story</a></div>
      <div><h3>Shopping in Nepal</h3><p>All prices are in Nepalese rupees (NPR). Check each product page for its current availability.</p></div>
      <div><h3>Ordering</h3><p>You can browse the catalogue here. Online ordering and payments are not available yet.</p></div>
    </div>
    <div className="copyright">© {new Date().getFullYear()} OKHRENI <span>Nepal &nbsp; / &nbsp; NPR</span></div>
  </footer>
}
