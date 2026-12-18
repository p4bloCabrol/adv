import { describe, expect, it } from 'vitest'
import { ApiError, NETWORK_FAILED, REQUEST_FAILED, chooseOuting, getHistory, logResult, streamChat } from './client'

const progress = { type: 'progress', tool: 'search_events', label: 'Buscando eventos' }
const answer = { type: 'answer', session_id: 's1', recommendation: { kind: 'question' } }

function sse(...events: object[]): Response {
  const text = events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join('')
  return new Response(text, { headers: { 'content-type': 'text/event-stream' } })
}

function brokenAfter(event: object): Response {
  // The first read gets the event, the second finds the connection reset. (Calling error()
  // right after enqueue() would drop the queued event before anyone read it.)
  let reads = 0
  const body = new ReadableStream({
    pull(controller) {
      if (reads++ === 0) controller.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`))
      else controller.error(new TypeError('connection reset'))
    },
  })
  return new Response(body)
}

async function collect(stream: AsyncGenerator<unknown>): Promise<unknown[]> {
  const events = []
  for await (const event of stream) events.push(event)
  return events
}

describe('streamChat', () => {
  it('sends the message, session and device, and yields each event', async () => {
    const calls: RequestInit[] = []
    const fetchFn = (async (_url: string, init: RequestInit) => {
      calls.push(init)
      return sse(progress, answer)
    }) as typeof fetch
    expect(await collect(streamChat('sábado', 's1', 'web-device', fetchFn))).toEqual([progress, answer])
    expect(JSON.parse(calls[0].body as string)).toEqual({ message: 'sábado', session_id: 's1' })
    expect((calls[0].headers as Record<string, string>)['X-Device-Id']).toBe('web-device')
  })

  it('retries once when the connection fails before the first event', async () => {
    let calls = 0
    const fetchFn = (async () => {
      calls++
      if (calls === 1) throw new TypeError('failed to fetch')
      return sse(answer)
    }) as typeof fetch
    expect(await collect(streamChat('hola', null, 'web-device', fetchFn))).toEqual([answer])
    expect(calls).toBe(2)
  })

  it('does not retry once an event arrived: the request already ran', async () => {
    let calls = 0
    const fetchFn = (async () => {
      calls++
      return brokenAfter(progress)
    }) as typeof fetch
    const events: unknown[] = []
    await expect(async () => {
      for await (const event of streamChat('hola', null, 'web-device', fetchFn)) events.push(event)
    }).rejects.toEqual(new ApiError(0, NETWORK_FAILED))
    expect(events).toEqual([progress])
    expect(calls).toBe(1)
  })

  it('turns a refusal into the API message, without retrying', async () => {
    let calls = 0
    const fetchFn = (async () => {
      calls++
      return Response.json({ detail: 'Ya usaste la búsqueda de planes de hoy.' }, { status: 429 })
    }) as typeof fetch
    const error = await collect(streamChat('hola', null, 'web-device', fetchFn)).catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect([error.status, error.message, calls]).toEqual([429, 'Ya usaste la búsqueda de planes de hoy.', 1])
  })

  it('gives up after two failed connections', async () => {
    const fetchFn = (async () => {
      throw new TypeError('failed to fetch')
    }) as typeof fetch
    await expect(collect(streamChat('hola', null, 'web-device', fetchFn))).rejects.toEqual(
      new ApiError(0, NETWORK_FAILED),
    )
  })
})

describe('streamChat after the server answered (found in review)', () => {
  it('never resends: the server may already have stored and counted the message', async () => {
    let calls = 0
    const brokenBeforeAnyEvent = (async () => {
      calls++
      return new Response(new ReadableStream({ pull: (c) => c.error(new TypeError('reset')) }))
    }) as typeof fetch
    await expect(collect(streamChat('hola', null, 'web-device', brokenBeforeAnyEvent))).rejects.toEqual(
      new ApiError(0, NETWORK_FAILED),
    )
    expect(calls).toBe(1)
  })

  it('fails a stream that ends without an answer or error, so the user always gets a reply', async () => {
    const fetchFn = (async () => sse(progress)) as typeof fetch
    const events: unknown[] = []
    await expect(async () => {
      for await (const event of streamChat('hola', null, 'web-device', fetchFn)) events.push(event)
    }).rejects.toEqual(new ApiError(0, NETWORK_FAILED))
    expect(events).toEqual([progress])
  })

  it("doesn't blame the connection for a request the API found invalid", async () => {
    const invalid = (async () =>
      Response.json({ detail: [{ msg: 'string does not match pattern' }] }, { status: 422 })) as typeof fetch
    await expect(collect(streamChat('hola', 'bad', 'web-device', invalid))).rejects.toEqual(
      new ApiError(422, REQUEST_FAILED),
    )
  })
})

describe('chooseOuting', () => {
  it('posts the session and plan, and maps errors to the API message', async () => {
    const ok = (async (_url: string, init: RequestInit) =>
      Response.json({ id: 'o1', body: JSON.parse(init.body as string) }, { status: 201 })) as typeof fetch
    expect(await chooseOuting('s1', 2, 'web-device', ok)).toEqual({
      id: 'o1', body: { session_id: 's1', plan_index: 2 },
    })
    const missing = (async () =>
      Response.json({ detail: 'No hay un plan con ese número.' }, { status: 404 })) as typeof fetch
    await expect(chooseOuting('s1', 2, 'web-device', missing)).rejects.toEqual(
      new ApiError(404, 'No hay un plan con ese número.'),
    )
    const down = (async () => { throw new TypeError('offline') }) as typeof fetch
    await expect(chooseOuting('s1', 0, 'web-device', down)).rejects.toEqual(new ApiError(0, NETWORK_FAILED))
  })
})

describe('outing history and results (D-28)', () => {
  it('reads the history with a GET as this device, and logs a result with a POST', async () => {
    const calls: { url: string; init: RequestInit }[] = []
    const fake = (async (url: string, init: RequestInit) => {
      calls.push({ url, init })
      return Response.json(init.method === 'GET' ? [] : { result: 'bad' })
    }) as typeof fetch

    expect(await getHistory('web-device', fake)).toEqual([])
    await logResult('o 1', { result: 'bad', aspects: { wait: 'hated' }, spend_per_person_ars: 5000 }, 'web-device', fake)

    expect(calls[0].url).toBe('/api/history')
    expect(calls[0].init).toMatchObject({ method: 'GET', headers: { 'X-Device-Id': 'web-device' } })
    expect(calls[0].init.body).toBeUndefined()
    expect(calls[1].url).toBe('/api/outings/o%201/result')
    expect(calls[1].init.method).toBe('POST')
    expect(JSON.parse(calls[1].init.body as string)).toEqual({
      result: 'bad', aspects: { wait: 'hated' }, spend_per_person_ars: 5000,
    })
  })

  it('shows the API message when a result is refused', async () => {
    const gone = (async () => Response.json({ detail: 'No encontré esa salida.' }, { status: 404 })) as typeof fetch
    await expect(logResult('o1', { result: 'ok' }, 'web-device', gone)).rejects.toEqual(
      new ApiError(404, 'No encontré esa salida.'),
    )
  })
})
