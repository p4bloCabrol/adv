import { useEffect, useRef, useState } from 'react'
import './App.css'
import {
  ApiError,
  getHistory,
  logResult,
  NETWORK_FAILED,
  streamChat,
  type HistoryEntry,
  type Plan,
  type Profile,
  type ResultRequest,
} from './api/client'
import { Answer } from './components/Answer'
import { Ask } from './components/Ask'
import { Bubble } from './components/Bubble'
import { Composer } from './components/Composer'
import { Confirmation } from './components/Confirmation'
import { ErrorNotice } from './components/ErrorNotice'
import { Header } from './components/Header'
import { HowDidItGo } from './components/HowDidItGo'
import { type Entry, loadChat, localDay, saveChat } from './lib/chat'
import { deviceId as loadDeviceId } from './lib/device'
import { dismissedToday, dismissToday, pendingOuting } from './lib/outings'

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
  /** An outing whose day passed with no result: the app asks how it went (D-28). */
  const [pending, setPending] = useState<HistoryEntry | null>(null)
  const [reporting, setReporting] = useState(false)
  const [thanks, setThanks] = useState(false)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const chatRef = useRef<HTMLElement>(null)
  /** "¿Cómo les fue?" was showing: when it closes, focus goes back to the chat. */
  const wasReporting = useRef(false)
  const nextId = useRef(Math.max(-1, ...(saved?.entries ?? []).map((e) => e.id)) + 1)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [entries, pending, thanks, reporting])

  useEffect(() => {
    saveChat(storage(), { day: chatDay.current, sessionId, entries })
  }, [entries, sessionId])

  useEffect(() => {
    const today = localDay()
    if (dismissedToday(storage(), today)) return
    let live = true
    getHistory(deviceId).then(
      (history) => live && setPending(pendingOuting(history, today)),
      () => {}, // no API, no question: the chat still works
    )
    return () => {
      live = false
    }
  }, [deviceId])

  useEffect(() => {
    // Not the text box: on a phone that would open the keyboard (found in review).
    if (wasReporting.current && !reporting) chatRef.current?.focus()
    wasReporting.current = reporting
  }, [reporting])

  function notNow() {
    dismissToday(storage(), localDay())
    setPending(null)
  }

  async function saveResult(result: ResultRequest) {
    if (!pending) return
    await logResult(pending.id, result, deviceId) // an ApiError shows on the screen
    setPending(null)
    setReporting(false)
    setThanks(true) // shown at the end of the chat, where it scrolls
  }

  function add(entry: NewEntry) {
    const id = nextId.current++
    setEntries((current) => [...current, { ...entry, id } as Entry])
    return id
  }

  async function send() {
    const message = draft.trim()
    if (!message || busy) return
    setAskResume(false) // writing again means carrying on
    setThanks(false)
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
    setReporting(false) // "+" on the "¿Cómo les fue?" screen goes back to an empty chat
    setThanks(false)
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
      {reporting && pending && !chosen && (
        <HowDidItGo outing={pending} onSave={saveResult} onBack={() => setReporting(false)} />
      )}
      {/* The chat stays mounted while the confirmation shows, so going back keeps which plan
          was chosen (found testing: remounting let the same plan be saved twice). */}
      <main className="chat" hidden={!!chosen || reporting} ref={chatRef} tabIndex={-1}>
        {entries.length === 0 && (
          <Bubble>
            Contame cómo es la salida: quiénes van, qué día y desde dónde. Te armo hasta 3
            planes en Paraná y Santa Fe, ordenados por el riesgo de clavarse.
          </Bubble>
        )}
        {entries.map((entry) => {
          if (entry.role === 'user') {
            return (
              <Bubble key={entry.id} from="user">
                {entry.text}
              </Bubble>
            )
          }
          if (entry.role === 'progress') {
            return (
              <Bubble key={entry.id} className="progress" live>
                {entry.label}
              </Bubble>
            )
          }
          if (entry.role === 'error') {
            return (
              <ErrorNotice key={entry.id}>{entry.text}</ErrorNotice>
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
        {/* At the end, with "¿Seguimos?": the chat scrolls there when it opens, so a
            question at the top would go unseen (found in review). */}
        {thanks && (
          <Bubble role="status">¡Gracias! Lo tengo en cuenta para las próximas salidas.</Bubble>
        )}
        {pending && (
          <Ask
            label="¿Cómo les fue?"
            question={`¿Cómo les fue en «${pending.title}»?`}
            no={{ text: 'Ahora no', onClick: notNow }}
            yes={{ text: 'Contar', onClick: () => setReporting(true) }}
          />
        )}
        {askResume && (
          <Ask
            label="Conversación de hoy"
            question="Tenés una conversación de hoy. ¿Seguimos o empezamos de nuevo?"
            no={{ text: 'Empezar de nuevo', onClick: startOver }}
            yes={{ text: 'Seguir', onClick: () => setAskResume(false) }}
          />
        )}
        <div ref={endRef} />
      </main>
      {!chosen && !reporting && (
        <Composer value={draft} busy={busy} inputRef={inputRef} onChange={setDraft} onSend={send} />
      )}
    </div>
  )
}
