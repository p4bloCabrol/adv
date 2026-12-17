import { describe, expect, it } from 'vitest'
import { SseParser } from './sse'

const progress = { type: 'progress', tool: 'search_events', label: 'Buscando eventos' }
const answer = { type: 'answer', session_id: 's1', recommendation: { kind: 'question' } }
const wire = `data: ${JSON.stringify(progress)}\n\n: ping\n\ndata: ${JSON.stringify(answer)}\n\n`

describe('SseParser', () => {
  it('reads several events from one chunk and skips keep-alive comments', () => {
    expect(new SseParser().push(wire)).toEqual([progress, answer])
  })

  it('reads events split across chunks at every possible point', () => {
    for (let cut = 1; cut < wire.length; cut++) {
      const parser = new SseParser()
      const events = [...parser.push(wire.slice(0, cut)), ...parser.push(wire.slice(cut))]
      expect(events, `cut at ${cut}`).toEqual([progress, answer])
    }
  })

  it('accepts \\r\\n line endings, even split between chunks', () => {
    const crlf = wire.replace(/\n/g, '\r\n')
    for (let cut = 1; cut < crlf.length; cut++) {
      const parser = new SseParser()
      const events = [...parser.push(crlf.slice(0, cut)), ...parser.push(crlf.slice(cut))]
      expect(events, `cut at ${cut}`).toEqual([progress, answer])
    }
  })

  it('returns a last event that arrived without its blank line', () => {
    const parser = new SseParser()
    expect(parser.push(`data: ${JSON.stringify(answer)}`)).toEqual([])
    expect(parser.end()).toEqual([answer])
    expect(parser.end()).toEqual([])
  })
})
