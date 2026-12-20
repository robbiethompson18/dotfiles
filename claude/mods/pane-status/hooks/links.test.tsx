import { expect, test } from 'claude-code/testing'

const LINK = 'mcp__pane-status__link'
const ABOVE_PROMPT = {
  plugin: 'pane-status',
  surface: 'terminal',
  component: 'AbovePrompt',
  props: {
    bodyColumns: 120,
    hasSurvey: false,
    isCollapsed: false,
    isWorking: false,
    maxRows: 20,
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
} as const

// The engine types a tool's name only once the mod that registers it has loaded, so the calls are cast.
function linkCall(paths: string[]) {
  return { tool: LINK, paths } as never
}

test('only the three newest links show, newest first, a repeat moving up', async $ => {
  for (const path of ['/Users/r/a.md', '/Users/r/b.md', '/Users/r/c.md', '/Users/r/d.md', '/Users/r/b.md']) {
    const called = await $.tool.call(linkCall([path]))
    expect('isError' in called && called.isError).toBeFalsy()
  }

  const ui = await $.ui.mount(ABOVE_PROMPT)
  const links = (await ui.findAll({ type: 'Link' })).map(l => l.props.href)
  expect(links).toEqual(['file:///Users/r/b.md', 'file:///Users/r/d.md', 'file:///Users/r/c.md'])
  await ui.unmount()
})

test('a relative path is refused and shows nothing', async $ => {
  const called = await $.tool.call(linkCall(['notes.md']))
  expect('isError' in called && called.isError).toBe(true)

  const ui = await $.ui.mount(ABOVE_PROMPT)
  expect(await ui.find({ type: 'Link' })).toBeUndefined()
  await ui.unmount()
})

test('/clear empties the links', async ($, on) => {
  on('classic.SessionStart', () => ({}))
  await $.tool.call(linkCall(['http://localhost:3000', '/Users/r/a.md:12']))
  await $.classic.SessionStart({ source: 'clear' })

  const ui = await $.ui.mount(ABOVE_PROMPT)
  expect(await ui.find({ type: 'Link' })).toBeUndefined()
  await ui.unmount()
})
