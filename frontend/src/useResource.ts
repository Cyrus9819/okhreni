import { useEffect, useState } from 'react'

type State<T> = { status: 'loading' | 'error' } | { status: 'ready', data: T }

export function useResource<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [state,setState] = useState<State<T>>({status:'loading'})
  const [attempt,setAttempt] = useState(0)
  useEffect(()=>{
    const controller = new AbortController()
    const timer = setTimeout(()=>controller.abort(),12000)
    let active = true
    load(controller.signal).then(data=>{
      if (active) setState({status:'ready',data})
    }).catch(()=>{
      if (active) setState({status:'error'})
    }).finally(()=>clearTimeout(timer))
    return ()=>{
      active = false
      clearTimeout(timer)
      controller.abort()
    }
  },[attempt,load])
  function retry() {
    setState({status:'loading'})
    setAttempt(n=>n+1)
  }
  return { ...state, retry }
}
