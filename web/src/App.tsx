import { useEffect, useRef, useState } from 'react'
import './App.css'
import {
  ApiError,
  NETWORK_FAILED,
  streamChat,
  type Plan,
  type Profile,
} from './api/client'
import { Answer } from './components/Answer'
import { Composer } from './components/Composer'
import { Confirmation } from './components/Confirmation'
import { Header } from './components/Header'
import { type Entry, loadChat, localDay, saveChat } from './lib/chat'
import { deviceId as loadDeviceId } from './lib/device'

/** localStorage, or a stand-in that keeps nothing when the browser blocks it. */
function storage(): Pick<Storage, 'getItem' | 'setItem' | 'removeItem'> {
  try {
    return window.localStorage
  } catch {
    return { getItem: () => null, setItem: () => {}, removeItem: () => {} }
  }
}

/** An entry without its id, for each kind of entry (Omit alone would merge the kinds). */
type NewEntry = Entry extends infer E ? (E extends Entry ? Omit<E, 'id'> : never) : never

const AGENT_FAILED = 'No pude armar la respuesta. Probá de nuevo en un rato.'

export default function App() {
  const [deviceId] = useState(() => loadDeviceId(storage()))
  // Today's chat, if the app was closed or reloaded (D-26); another day's is dropped.
  const [saved] = useState(() => loadChat(storage(), localDay()))
  /** The day this chat started: it expires at that day's end, even if replies come after midnight. */
  const chatDay = useRef(saved?.day ?? localDay())
  /** Bumped by "+": events from a request sent before it belong to a discarded chat. */
  const generation = useRef(0)
  const [entries, setEntries] = useState<Entry[]>(saved?.entries ?? [])
  const [sessionId, setSessionId] = useState<string | null>(saved?.sessionId ?? null)
  /** A restored chat asks first: carry on, or start a new outing. */
  const [askResume, setAskResume] = useState(saved !== null)
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [chosen, setChosen] = useState<{ plan: Plan; profile: Profile } | null>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const nextId = useRef(Math.max(-1, ...(saved?.entries ?? []).map((e) => e.id)) + 1)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [entries])

  useEffect(() => {
    saveChat(storage(), { day: chatDay.current, sessionId, entries })
  }, [entries, sessionId])

  function add(entry: NewEntry) {
    const id = nextId.current++
    setEntries((current) => [...current, { ...entry, id } as Entry])
    return id
  }

  async function send() {
    const message = draft.trim()
    if (!message || busy) return
    setAskResume(false) // writing again means carrying on
    setDraft('')
    setBusy(true)
    if (entries.length === 0) chatDay.current = localDay() // a new chat starts today
    const mine = generation.current
    const current = () => generation.current === mine
    add({ role: 'user', text: message })
    const progressId = add({ role: 'progress', label: 'Pensando…' })
    const dropProgress = () => setEntries((current) => current.filter((e) => e.id !== progressId))
    try {
      for await (const event of streamChat(message, sessionId, deviceId)) {
        if (!current()) return // "+" was tapped: this answer belongs to the discarded chat
        if (event.type === 'progress') {
          setEntries((current) =>
            current.map((e) => (e.id === progressId ? { ...e, label: `${event.label}…` } : e)),
          )
        } else if (event.type === 'answer') {
          dropProgress()
          setSessionId(event.session_id)
          add({
            role: 'answer',
            answer: event.recommendation,
            sessionId: event.session_id,
            chosenIndex: null,
          })
        } else {
          dropProgress()
          add({ role: 'error', text: event.message || AGENT_FAILED })
        }
      }
    } catch (error) {
      if (!current()) return
      dropProgress()
      add({ role: 'error', text: error instanceof ApiError ? error.message : NETWORK_FAILED })
    } finally {
      if (current()) {
        dropProgress()
        setBusy(false)
      }
    }
  }

  function prefill(text: string) {
    setAskResume(false) // changing a plan means carrying on
    setDraft(text)
    // Focus inside the tap itself: phones open the keyboard only for a focus the user's
    // gesture caused, not one a frame later (found testing on a phone).
    const input = inputRef.current
    if (!input) return
    input.value = text
    input.focus()
    input.setSelectionRange(text.length, text.length)
    input.scrollIntoView({ block: 'nearest' })
  }

  function startOver() {
    generation.current++ // ignore whatever a request still running brings back
    chatDay.current = localDay()
    setBusy(false)
    setAskResume(false)
    setEntries([])
    setSessionId(null)
    setChosen(null)
    setDraft('')
    window.scrollTo({ top: 0 })
    inputRef.current?.focus()
  }

  return (
    <div className="app">
      <Header onNew={startOver} canStartOver={entries.length > 0 || draft !== '' || !!chosen} />
      {chosen && (
        <Confirmation plan={chosen.plan} profile={chosen.profile} onBack={() => setChosen(null)} />
      )}
      {/* The chat stays mounted while the confirmation shows, so going back keeps which plan
          was chosen (found testing: remounting let the same plan be saved twice). */}
      <main className="chat" hidden={!!chosen}>
        {entries.length === 0 && (
          <p className="bubble bubble-agent">
            Contame cómo es la salida: quiénes van, qué día y desde dónde. Te armo hasta 3
            planes en Paraná y Santa Fe, ordenados por el riesgo de clavarse.
          </p>
        )}
        {entries.map((entry) => {
          if (entry.role === 'user') {
            return (
              <p key={entry.id} className="bubble bubble-user">
                {entry.text}
              </p>
            )
          }
          if (entry.role === 'progress') {
            return (
              <p key={entry.id} className="bubble bubble-agent progress" aria-live="polite">
                {entry.label}
              </p>
            )
          }
          if (entry.role === 'error') {
            return (
              <p key={entry.id} className="notice notice-error" role="alert">
                {entry.text}
              </p>
            )
          }
          return (
            <Answer
              key={entry.id}
              answer={entry.answer}
              sessionId={entry.sessionId}
              deviceId={deviceId}
              chosen={entry.chosenIndex}
              onPrefill={prefill}
              onChosen={(index, plan, profile) => {
                setEntries((current) =>
                  current.map((e) =>
                    e.id === entry.id && e.role === 'answer' ? { ...e, chosenIndex: index } : e,
                  ),
                )
                setChosen({ plan, profile })
                window.scrollTo({ top: 0 })
              }}
            />
          )
        })}
        {askResume && (
          <div className="resume" role="group" aria-label="Conversación de hoy">
            <p>Tenés una conversación de hoy. ¿Seguimos o empezamos de nuevo?</p>
            <div className="resume-actions">
              <button type="button" className="secondary" onClick={startOver}>
                Empezar de nuevo
              </button>
              <button type="button" className="primary" onClick={() => setAskResume(false)}>
                Seguir
              </button>
            </div>
          </div>
        )}
        <div ref={endRef} />
      </main>
      {!chosen && (
        <Composer value={draft} busy={busy} inputRef={inputRef} onChange={setDraft} onSend={send} />
      )}
    </div>
  )
}
