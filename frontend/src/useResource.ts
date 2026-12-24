import { MissingEndpoint } from './session'
import { useEffect, useState } from 'react'

type State<T> = { missing?:string } & ({ status: 'loading' | 'error' } | { status: 'ready', data: T })

export function useResource<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [state,setState] = useState<State<T>>({status:'loading'})
  const [attempt,setAttempt] = useState(0)
  useEffect(()=>{
    const controller = new AbortController()
    const timer = setTimeout(()=>controller.abort(),12000)
    let active = true
    load(controller.signal).then(data=>{
      if (active) setState({status:'ready',data})
    }).catch(error=>{
      if (active) setState({status:'error',missing:error instanceof MissingEndpoint?error.message:undefined})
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
