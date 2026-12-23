import type { EngineInterface, Register, SessionMessage } from 'claude-code'

const CC_STATE = 'repos/dotfiles/bin/cc-state'
const POLL_MS = 1_000
// Keyed by the state bin/cc-state writes to the label file.
const BANNERS: Record<string, { text: string; backgroundColor: string }> = {
  coding: { text: 'CODING', backgroundColor: 'warning' },
  experiment: { text: 'MID EXPERIMENT', backgroundColor: '#af87ff' },
  'review-bots': { text: 'REVIEW (CI/bots)', backgroundColor: 'success' },
  'intermediate-results': { text: 'INTERMEDIATE RESULTS', backgroundColor: '#87d7ff' },
  results: { text: 'FINAL RESULTS', backgroundColor: 'blue' },
  quiz: { text: 'QUIZ', backgroundColor: '#ff5fd7' },
  questions: { text: 'QUESTIONS', backgroundColor: 'claude' },
  blocked: { text: 'BLOCKED', backgroundColor: 'error' },
}
// Robbie's mode, keyed by what the /insta, /discover and /go skills write to the mode file. It stacks above the model's state.
const MODES: Record<string, { text: string; backgroundColor: string }> = {
  insta: { text: 'INSTA', backgroundColor: '#ffffff' },
  discovering: { text: 'DISCOVERING', backgroundColor: '#afd7ff' },
  implementing: { text: 'IMPLEMENTING', backgroundColor: '#5fd75f' },
}
const QUESTION_COLOR = '#ffaf5f'
// One row per change waiting on Robbie, from the .review file; the text after the label should carry the PR link.
const REVIEW_COLOR = 'cyan'
// A GitHub PR or issue URL in a review row is drawn as `#<number>`, an OSC 8 hyperlink to the URL.
const GITHUB_URL = /https:\/\/github\.com\/[^\s/]+\/[^\s/]+\/(?:pull|issues)\/(\d+)\S*/g
const SUBAGENT_COLOR = '#6c6c6c'
const MAX_SUBAGENT_ROWS = 5
const MAX_LINKS = 3
// The model adds links by calling this tool; nothing scans its prose. Its full name is mcp__<plugin>__<name>.
const LINK_TOOL = 'mcp__pane-status__link'
// The engine's typed tool names only include this tool once it has loaded, so the tool.run matcher uses a RegExp.
const LINK_TOOL_PATTERN = /^mcp__pane-status__link$/
const LINK_TOOL_DESCRIPTION = [
  'Show files or URLs to Robbie as clickable rows above his prompt bar. Only the 3 newest links show;',
  'older ones fall off, and there is no way to remove one.',
  'Call it whenever you create or write a file he may want to open (a report, notes, a plot, a script),',
  'when you name a file he should look at, and when you start a local dev server.',
  'Each entry is an absolute file path (optionally with a :line suffix) or an http(s) URL.',
  'Pass the most important one first.',
].join(' ')

// Greedy word wrap, so each banner row can be padded to the full width and the background stays solid.
function wrapRows(text: string, width: number): string[] {
  const rows: string[] = []
  let row = ''
  for (const word of text.split(' ')) {
    if (row !== '' && row.length + 1 + word.length > width) {
      rows.push(row)
      row = word
    } else {
      row = row === '' ? word : `${row} ${word}`
    }
  }
  return [...rows, row].map(r => ` ${r}`.padEnd(width + 1))
}

// Elapsed time as the engine's own agent list writes it: `44s`, `2m 44s`, `1h 2m`.
function formatElapsed(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  if (seconds < 60) {
    return `${seconds}s`
  }
  const minutes = Math.floor(seconds / 60)
  return minutes < 60 ? `${minutes}m ${seconds % 60}s` : `${Math.floor(minutes / 60)}h ${minutes % 60}m`
}

function formatTokens(count: number): string {
  if (count < 1_000) {
    return `${count}`
  }
  return count < 1_000_000 ? `${(count / 1_000).toFixed(1)}k` : `${(count / 1_000_000).toFixed(1)}M`
}

// The link tool's `paths` argument, cleaned, or the reason it is refused.
function parseLinks(paths: unknown): string[] | { deny: string } {
  if (!Array.isArray(paths) || paths.length === 0 || !paths.every(p => typeof p === 'string')) {
    return { deny: '`paths` must be a non-empty array of strings.' }
  }
  const links = paths.map(p => p.trim().replace(/^file:\/\//, ''))
  const bad = links.filter(link => !link.startsWith('/') && !/^https?:\/\//.test(link))
  return bad.length === 0 ? links : { deny: `Not an absolute path or http(s) URL: ${bad.join(', ')}` }
}

// New links go on top; one already shown moves up instead of showing twice.
function pushLinks(shown: readonly string[], added: readonly string[]): string[] {
  return [...new Set([...added, ...shown])].slice(0, MAX_LINKS)
}

// The links as the transcript's successful link calls left them, for a resumed or reloaded session.
function linksFromTranscript(messages: readonly SessionMessage[]): string[] {
  return messages
    .flatMap(m => m.toolUses)
    .filter(use => use.tool === LINK_TOOL && use.isError !== true)
    .reduce<string[]>((shown, use) => {
      const added = parseLinks(use.input.paths)
      return Array.isArray(added) ? pushLinks(shown, added) : shown
    }, [])
}

async function linksFromSession($: EngineInterface): Promise<string[]> {
  const messages = await $.session.messages()
  return 'deny' in messages ? [] : linksFromTranscript(messages)
}

// What a click on a link opens: the URL itself, or the file without its `:line` suffix.
function hrefFor(link: string): string {
  return link.startsWith('/') ? `file://${link.replace(/(:\d+)+$/, '')}` : link
}

export const register: Register = on => {
  let banner: string | undefined
  // What the model needs from Robbie, one entry per `cc-state blocked` argument.
  let blockedReasons: string[] = []
  let mode: string | undefined
  let questions: string[] = []
  let reviews: string[] = []
  let subagents: { name: string; stats: string }[] = []
  // False outside iTerm2, where nothing polls and no gray rows are drawn.
  let drawsSubagentRows = false
  let links: string[] = []

  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'state',
      description: 'Set the workflow state shown in the banner above the prompt',
      argumentHint:
        'coding | experiment | review-bots | intermediate-results | results | quiz | questions | blocked | review-robbie <PR url> | reviewed | mode insta|discovering|implementing | clear',
      immediate: true,
    })

    // Not tied to cc-state's files, so this works outside iTerm2 too.
    await $.tool.register({
      name: 'link',
      description: LINK_TOOL_DESCRIPTION,
      inputSchema: {
        type: 'object',
        properties: {
          paths: {
            type: 'array',
            items: { type: 'string' },
            minItems: 1,
            description: 'Absolute file paths or http(s) URLs, most important first.',
          },
        },
        required: ['paths'],
      },
      // In the prompt, not behind ToolSearch: it is meant to be called often.
      isDeferred: false,
      isConcurrencySafe: true,
      title: 'Link',
    })
    // A reload of this module starts with empty variables, so pick the links back up from the transcript.
    links = await linksFromSession($)
    $.ui.invalidate('ui.render')

    const pane = (await $.env.get('ITERM_SESSION_ID'))?.split(':')[1]
    if (pane === undefined) {
      return next(e)
    }
    const labelFile = `${await $.env.get('HOME')}/.cache/cc-state/${pane}.label`
    const questionFile = labelFile.replace(/\.label$/, '.question')
    const whyFile = labelFile.replace(/\.label$/, '.why')
    const modeFile = labelFile.replace(/\.label$/, '.mode')
    const reviewFile = labelFile.replace(/\.label$/, '.review')
    drawsSubagentRows = true
    $.clock.every(POLL_MS, async () => {
      const label = (await $.fs.read(labelFile).catch(() => '')).trim()
      const wantedBanner = label in BANNERS ? label : undefined
      if (banner !== wantedBanner) {
        banner = wantedBanner
        $.ui.invalidate('ui.render')
      }
      const wantedReasons = (await $.fs.read(whyFile).catch(() => ''))
        .split('\n')
        .map(r => r.trim())
        .filter(r => r !== '')
      if (wantedReasons.join('\n') !== blockedReasons.join('\n')) {
        blockedReasons = wantedReasons
        $.ui.invalidate('ui.render')
      }
      const modeLabel = (await $.fs.read(modeFile).catch(() => '')).trim()
      const wantedMode = modeLabel in MODES ? modeLabel : undefined
      if (mode !== wantedMode) {
        mode = wantedMode
        $.ui.invalidate('ui.render')
      }
      const wantedQuestions = (await $.fs.read(questionFile).catch(() => ''))
        .split('\n')
        .map(q => q.trim())
        .filter(q => q !== '')
      if (wantedQuestions.join('\n') !== questions.join('\n')) {
        questions = wantedQuestions
        $.ui.invalidate('ui.render')
      }
      const wantedReviews = (await $.fs.read(reviewFile).catch(() => ''))
        .split('\n')
        .map(r => r.trim())
        .filter(r => r !== '')
      if (wantedReviews.join('\n') !== reviews.join('\n')) {
        reviews = wantedReviews
        $.ui.invalidate('ui.render')
      }
      // Live subagents, one gray row each. Finished ones linger in the list for a while, hence the filter.
      // The elapsed time is part of the row, so while any subagent lives this redraws every second.
      const now = await $.clock.now()
      const wantedSubagents = (await $.agent.list().catch(() => []))
        .filter(a => a.status === 'pending' || a.status === 'running' || a.status === 'waiting')
        .map(a => ({
          name: a.type === 'general-purpose' || a.type === 'claude' ? a.description : `${a.description} (${a.type})`,
          // tokenCount is 0 until the agent's first request is answered.
          stats: [formatElapsed(now - a.startTime), ...(a.tokenCount > 0 ? [`${formatTokens(a.tokenCount)} tokens`] : [])].join(' · '),
        }))
      if (JSON.stringify(wantedSubagents) !== JSON.stringify(subagents)) {
        subagents = wantedSubagents
        $.ui.invalidate('ui.render')
      }
    })

    return next(e)
  })

  // A subagent's call shows too: the rows are Robbie's, whoever found the file.
  on('tool.run', { tool: LINK_TOOL_PATTERN }, ($, e) => {
    const added = parseLinks((e as Record<string, unknown>).paths)
    if (!Array.isArray(added)) {
      return added
    }
    links = pushLinks(links, added)
    $.ui.invalidate('ui.render')
    return { result: `Showing: ${links.join(', ')}` }
  })

  // /clear starts an empty transcript, /resume an old one: the links follow it.
  on('classic.SessionStart', async ($, e, next) => {
    if (e.source === 'clear') {
      links = []
      $.ui.invalidate('ui.render')
    } else if (e.source === 'resume') {
      links = await linksFromSession($)
      $.ui.invalidate('ui.render')
    }

    return next(e)
  })

  // The prompt bar's own color can only change through /color, which prints to the transcript, so the banner is a row of its own right above the bar.
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const below = await next(e)
    const state = banner === undefined ? undefined : BANNERS[banner]
    const modeBanner = mode === undefined ? undefined : MODES[mode]
    if (
      (state === undefined &&
        modeBanner === undefined &&
        questions.length === 0 &&
        reviews.length === 0 &&
        subagents.length === 0 &&
        links.length === 0) ||
      e.props.hasSurvey
    ) {
      return below
    }
    const { Box, Text, Link } = $.ui.resolve(e)
    const width = e.props.bodyColumns
    // A path too long for the row keeps its tail, where the file name is; the click still opens the whole path.
    const linkColumns = width - 9
    const shownLinks = links.map(link => ({
      href: hrefFor(link),
      text: link.length > linkColumns ? `…${link.slice(1 - linkColumns)}` : link,
    }))
    const questionRows = questions.flatMap(q => wrapRows(`NON-BLOCKING QUESTION: ${q}`, width - 1))
    // Wrapped, not truncated, so any other URL (or a branch name) stays whole and iTerm2 can still cmd-click it.
    const reviewRows = reviews.flatMap(r => {
      const links = new Map<string, string>()
      const text = r.replace(GITHUB_URL, (url, number: string) => {
        links.set(`#${number}`, url)
        return `#${number}`
      })
      return wrapRows(`REVIEW (robbie): ${text}`, width - 1).map(row =>
        row.split(/(#\d+)/).map((part, j) => {
          const href = links.get(part)
          return href === undefined ? part : <Link key={`link-${j}`} href={href}>{part}</Link>
        }),
      )
    })
    // cc-state writes .why just before the label, so only `blocked` may show it, not the state it replaces.
    const [firstReason, ...moreReasons] = banner === 'blocked' ? blockedReasons : []
    const stateRows = state === undefined
      ? []
      : [firstReason === undefined ? state.text : `${state.text}: ${firstReason}`, ...moreReasons].flatMap(line => wrapRows(line, width - 1))
    const shownSubagents = subagents.length <= MAX_SUBAGENT_ROWS
      ? subagents
      : [...subagents.slice(0, MAX_SUBAGENT_ROWS - 1), { name: `+${subagents.length - MAX_SUBAGENT_ROWS + 1} more`, stats: '' }]
    // Name on the left, stats flush right with a one-column margin; a long name is cut so the stats always fit.
    const subagentRows = shownSubagents.map(({ name, stats }) => {
      const nameColumns = width - stats.length - 2
      return stats === ''
        ? ` SUB: ${name}`.padEnd(width)
        : `${` SUB: ${name}`.slice(0, nameColumns).padEnd(nameColumns)} ${stats} `
    })

    return (
      <Box flexDirection="column">
        {below}
        {shownLinks.map(({ href, text }, i) => (
          <Text key={`file-link-${i}`} wrap="truncate-end">
            <Text bold>{i === 0 ? ' Links:' : '       '}</Text> <Link href={href}>{text}</Link>
          </Text>
        ))}
        {questionRows.map((row, i) => (
          <Text key={`question-${i}`} bold color="inverseText" backgroundColor={QUESTION_COLOR} wrap="truncate-end">
            {row}
          </Text>
        ))}
        {subagentRows.map((row, i) => (
          <Text key={`subagent-${i}`} bold color="inverseText" backgroundColor={SUBAGENT_COLOR} wrap="truncate-end">
            {row}
          </Text>
        ))}
        {reviewRows.map((row, i) => (
          <Text key={`review-${i}`} bold color="inverseText" backgroundColor={REVIEW_COLOR} wrap="truncate-end">
            {row}
          </Text>
        ))}
        {modeBanner !== undefined && (
          <Text key="mode" bold color="inverseText" backgroundColor={modeBanner.backgroundColor} wrap="truncate-end">
            {` ${modeBanner.text}`.padEnd(width)}
          </Text>
        )}
        {stateRows.map((row, i) => (
          <Text key={`banner-${i}`} bold color="inverseText" backgroundColor={state?.backgroundColor} wrap="truncate-end">
            {row}
          </Text>
        ))}
      </Box>
    )
  })

  // The hint line under the prompt carries the engine's background-task pills (`3 shells`, `2 agents`,
  // `↓ to manage`). The gray rows above the prompt replace them, so drop those segments.
  on('ui.render', { component: 'PromptHint' }, async ($, e, next) => {
    const kept = e.props.hint
      .split(' · ')
      .filter(segment => !/^\d+ [a-z]+$/.test(segment) && segment !== '↓ to manage')
    return next({ ...e, props: { ...e.props, hint: kept.join(' · ') } })
  })

  // The engine's agent list under the prompt shows the same agents as the gray rows, so hide its rows.
  // A hidden row leaves that list's drawing, count and keys; the agent stays in the background-tasks dialog.
  on('ui.render', { component: 'AgentRow' }, async ($, e, next) =>
    next(drawsSubagentRows ? { ...e, props: { ...e.props, isHidden: true } } : e),
  )

  on('command.run', { command: 'state' }, async ($, e) => {
    const state = e.args.trim()
    const ran = await $.process.run([`${await $.env.get('HOME')}/${CC_STATE}`, ...state.split(/\s+/)])

    return { text: ran.exitCode === 0 ? `State: ${state}` : ran.stderr.trim() }
  })
}
