/**
 * The stage 4 API, typed from docs/api/openapi.json (schema.d.ts is generated: npm run types).
 */
import { SseParser } from '../lib/sse'
import type { components } from './schema'

type Schemas = components['schemas']
export type Recommendation = Schemas['Recommendation']
export type Plan = Schemas['Plan']
export type Step = Schemas['Step']
export type Profile = Schemas['Profile']
export type Outing = Schemas['Outing']
export type HistoryEntry = Schemas['HistoryEntry']
export type ResultRequest = Schemas['ResultRequest']
export type LoggedResult = Schemas['LoggedResult']
export type Aspect = Schemas['Aspect']
export type Feeling = Schemas['Feeling']
export type Result = Schemas['Result']
export type ChatEvent = Schemas['ProgressEvent'] | Schemas['AnswerEvent'] | Schemas['ErrorEvent']

export const API = '/api'
export const NETWORK_FAILED = 'No me pude conectar. Revisá la conexión y probá de nuevo.'
export const REQUEST_FAILED = 'No pude procesar ese pedido. Probá de nuevo o empezá una salida nueva.'

/** The API said no: `message` is its Spanish `detail` when it sent one. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function apiError(response: Response): Promise<ApiError> {
  let detail: unknown
  try {
    detail = (await response.json()).detail
  } catch {
    detail = undefined
  }
  // FastAPI's own 422 has a list as detail: the connection worked, so don't blame it.
  return new ApiError(response.status, typeof detail === 'string' ? detail : REQUEST_FAILED)
}

/**
 * POST /chat, yielding each event as it arrives, ending with `answer` or `error`.
 *
 * Only a request that never reached the server (fetch itself failed) is retried, once
 * (D-26): once the server answered, it may already have stored and counted the message, so
 * resending it would use up two messages for one question. A stream that ends without
 * `answer` or `error` is a failure, so the user is never left without a reply.
 */
export async function* streamChat(
  message: string,
  sessionId: string | null,
  deviceId: string,
  fetchFn: typeof fetch = fetch,
): AsyncGenerator<ChatEvent> {
  const body = JSON.stringify(sessionId ? { message, session_id: sessionId } : { message })
  const request = () =>
    fetchFn(`${API}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Id': deviceId },
      body,
    })
  let response: Response
  try {
    response = await request()
  } catch {
    try {
      response = await request()
    } catch {
      throw new ApiError(0, NETWORK_FAILED)
    }
  }
  if (!response.ok) throw await apiError(response)
  if (!response.body) throw new ApiError(0, NETWORK_FAILED)
  const parser = new SseParser()
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let finished = false
  try {
    for (;;) {
      const { done, value } = await reader.read()
      for (const event of (done ? parser.end() : parser.push(value)) as ChatEvent[]) {
        finished ||= event.type === 'answer' || event.type === 'error'
        yield event
      }
      if (done) break
    }
  } catch {
    throw new ApiError(0, NETWORK_FAILED) // the connection dropped, or a line wasn't JSON
  }
  if (!finished) throw new ApiError(0, NETWORK_FAILED)
}

/** One JSON request to the API, as this device; network and API errors become ApiError. */
async function request<T>(
  path: string,
  deviceId: string,
  fetchFn: typeof fetch,
  body?: unknown,
): Promise<T> {
  let response: Response
  try {
    response = await fetchFn(`${API}${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: {
        'X-Device-Id': deviceId,
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, NETWORK_FAILED)
  }
  if (!response.ok) throw await apiError(response)
  return (await response.json()) as T
}

/** POST /outings: "Vamos con este plan". */
export function chooseOuting(
  sessionId: string,
  planIndex: number,
  deviceId: string,
  fetchFn: typeof fetch = fetch,
): Promise<Outing> {
  return request(`/outings`, deviceId, fetchFn, { session_id: sessionId, plan_index: planIndex })
}

/** This device's outings, newest first, each with its result once logged (D-28). */
export function getHistory(deviceId: string, fetchFn: typeof fetch = fetch): Promise<HistoryEntry[]> {
  return request('/history', deviceId, fetchFn)
}

/** "¿Cómo les fue?": logging again replaces the earlier result. */
export function logResult(
  outingId: string,
  result: ResultRequest,
  deviceId: string,
  fetchFn: typeof fetch = fetch,
): Promise<LoggedResult> {
  return request(`/outings/${encodeURIComponent(outingId)}/result`, deviceId, fetchFn, result)
}
