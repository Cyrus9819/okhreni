import { useEffect, useRef, useState, type FormEvent } from 'react'
import { adminClient, checkSession, login, message, type Client } from './client'

export function useAdminSession() {
  const [api,setApi] = useState<Client>()
  const [notice,setNotice] = useState('')
  const [busy,setBusy] = useState(false)
  const [checking,setChecking] = useState(true)
  const channel = useRef<BroadcastChannel | undefined>(undefined)
  const current = useRef<Client | undefined>(undefined)
  const generation = useRef(0)
  const timer = useRef<number | undefined>(undefined)
  const last = useRef(0)
  const deadline = useRef(0)

  function clear(reason:string) {
    generation.current++
    clearTimeout(timer.current)
    current.current?.stop()
    current.current = undefined
    setApi(undefined)
    setNotice(reason)
    setChecking(false)
  }

  function accept(seconds:number) {
    if (!(seconds > 0)) return clear('Session ended. Sign in again.')
    if (!current.current) {
      const client = adminClient(()=>{
        if(current.current===client) clear('Session ended. Sign in again.')
      })
      current.current = client
      setApi(client)
    }
    setNotice('')
    setChecking(false)
    clearTimeout(timer.current)
    // Read the server deadline again in case another tab renewed the cookie.
    deadline.current = Date.now()+seconds*1000
    timer.current = window.setTimeout(lockAndCheck,Math.ceil(seconds*1000))
  }

  function lockAndCheck() {
    // Never leave private views visible while waiting on an unavailable API.
    // A different tab may still have a current cookie, so validate without renewal.
    clear('Session ended. Sign in again.')
    void sync(false)
  }

  async function sync(active:boolean) {
    const id = ++generation.current
    let denied = false
    try {
      const result = await checkSession(active,()=>{denied=true})
      if(id!==generation.current) return
      accept(result.remaining)
      if(active) channel.current?.postMessage('check')
    } catch {
      if(id!==generation.current) return
      if(denied) return clear(deadline.current?'Session ended. Sign in again.':'')
      // A failed renewal grants no extra time. Keep edits only while the
      // last confirmed deadline is still in the future.
      if(current.current && Date.now()<deadline.current) {
        setNotice('Connection interrupted. Session renewal could not be confirmed.')
      } else clear('Could not verify session. Reload to retry.')
    }
  }

  useEffect(()=>{
    document.title = 'Administration · OKHRENI'
    const bus = new BroadcastChannel('okhreni-admin')
    channel.current = bus
    bus.onmessage = ({data})=>{
      if(data==='logout') return clear('Signed out.')
      if(data==='login') clear('')
      void sync(false)
    }
    const resume = ()=>{
      if(document.hidden) return
      if(current.current && Date.now()>=deadline.current) return lockAndCheck()
      void sync(false)
    }
    const activity = (event:Event)=>{
      if(!event.isTrusted || !current.current || document.hidden) return
      if(Date.now()>=deadline.current) return lockAndCheck()
      if(event.target instanceof Element && event.target.closest('header button')) return
      if(event instanceof KeyboardEvent && (event.repeat || event.ctrlKey || event.metaKey ||
        ['F5','Control','Meta','Alt','Shift'].includes(event.key))) return
      if(Date.now()-last.current < 1000) return
      last.current = Date.now()
      void sync(true)
    }
    const events = ['pointerdown','keydown']
    events.forEach(name=>window.addEventListener(name,activity,{passive:true}))
    document.addEventListener('visibilitychange',resume)
    window.addEventListener('online',resume)
    window.addEventListener('pageshow',resume)
    void sync(false)
    return ()=>{
      generation.current++
      clearTimeout(timer.current)
      current.current?.stop()
      bus.close()
      events.forEach(name=>window.removeEventListener(name,activity))
      document.removeEventListener('visibilitychange',resume)
      window.removeEventListener('online',resume)
      window.removeEventListener('pageshow',resume)
    }
  },[])

  async function signIn(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setNotice('')
    try {
      const result = await login(String(form.get('email')).trim(),String(form.get('password')))
      generation.current++
      accept(result.remaining)
      channel.current?.postMessage('login')
    } catch(error) { setNotice(message(error)) }
    finally { setBusy(false) }
  }

  async function signOut() {
    if(!api) return
    deadline.current = 0
    clear('')
    setBusy(true)
    try {
      await api.logout()
      clear('Signed out.')
      channel.current?.postMessage('logout')
    } catch { clear('Server logout could not be confirmed. Reconnect and retry.') }
    finally { setBusy(false) }
  }
  return {api,checking,notice,busy,signIn,signOut}
}
