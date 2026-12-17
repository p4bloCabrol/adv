/**
 * Server-Sent Events parser for the POST /chat stream (D-24, D-26).
 *
 * `EventSource` can't send a POST, so the client reads the body itself. Chunks can split an
 * event, or a line ending, anywhere; this keeps the unfinished part until the next chunk.
 * Only `data:` lines matter: FastAPI's keep-alive pings are comments and are skipped.
 */
export class SseParser {
  private buffer = ''

  /** Feed one chunk of text; returns the events it completed, parsed as JSON. */
  push(chunk: string): unknown[] {
    this.buffer += chunk
    // A trailing "\r" may be the first half of "\r\n": keep it for the next chunk.
    const hold = this.buffer.endsWith('\r') ? '\r' : ''
    const text = (hold ? this.buffer.slice(0, -1) : this.buffer).replace(/\r\n?/g, '\n')
    const blocks = text.split('\n\n')
    this.buffer = blocks.pop()! + hold
    return blocks.map(dataOf).filter((data) => data !== null).map((data) => JSON.parse(data))
  }

  /** The stream ended: whatever is left is one last event, if it has data. */
  end(): unknown[] {
    const rest = this.buffer
    this.buffer = ''
    const data = dataOf(rest.replace(/\r\n?/g, '\n'))
    return data === null ? [] : [JSON.parse(data)]
  }
}

function dataOf(block: string): string | null {
  const lines = block
    .split('\n')
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).replace(/^ /, ''))
  return lines.length ? lines.join('\n') : null
}
