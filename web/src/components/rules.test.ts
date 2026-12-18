/**
 * Project rules for components, checked so CI enforces them (CLAUDE.md, Testing; D-29):
 * every component has a test, and one that reacts to taps, keys or focus has an interaction
 * test. "Has a test" means a test file imports it by name.
 */
import { describe, expect, it } from 'vitest'

// The files' text, read by Vite: no Node APIs, so it type-checks with the web's settings.
const componentFiles = import.meta.glob<string>(['./*.tsx', '!./*.test.tsx'], {
  query: '?raw',
  import: 'default',
  eager: true,
})
const testFiles = import.meta.glob<string>('../**/*.test.{ts,tsx}', {
  query: '?raw',
  import: 'default',
  eager: true,
})

const components = Object.entries(componentFiles).map(([path, source]) => ({
  name: path.replace('./', '').replace('.tsx', ''),
  source,
}))
const tests = Object.entries(testFiles)

/** Does this test file import the component from its module, statically or with import()? */
function imports(source: string, name: string): boolean {
  return new RegExp(`(from |import\\()'(\\./|\\.\\./|\\./components/|\\.\\./components/)${name}'`).test(source)
}

const REACTS = /\bon(Click|KeyDown|KeyUp|Change|Submit|Input)=|\.focus\(/

describe('component rules', () => {
  it('finds the components and the tests', () => {
    expect(components.length).toBeGreaterThan(5)
    expect(tests.length).toBeGreaterThan(5)
  })

  for (const { name, source } of components) {
    it(`${name} has a test`, () => {
      const found = tests.filter(([, test]) => imports(test, name)).map(([path]) => path)
      expect(found, `no test imports ${name}`).not.toEqual([])
    })

    if (REACTS.test(source)) {
      it(`${name} reacts to the user, so it has an interaction test`, () => {
        const found = tests
          .filter(([path, test]) => path.includes('.interaction.') && imports(test, name))
          .map(([path]) => path)
        expect(found, `no *.interaction.test.tsx imports ${name}`).not.toEqual([])
      })
    }
  }
})
