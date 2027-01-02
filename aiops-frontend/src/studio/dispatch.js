// Deterministic rehearsal clock. No notifications, production writes or secrets.
export const roster = [
  { name: 'Ari', zone: 'Asia/Kolkata', start: 0, end: 8 },
  { name: 'Kai', zone: 'Europe/London', start: 8, end: 16 },
  { name: 'Sam', zone: 'America/Chicago', start: 16, end: 24 },
]
export function rotation(hour) {
  const i = roster.findIndex((r) => r.start <= hour && hour < r.end)
  if (i < 0) throw Error('Choose a UTC hour')
  return [roster[i], roster[(i + 1) % roster.length]]
}
export const initial = () => ({
  clock: 0,
  roles: { Commander: 'Ari', Operations: 'Kai', Communications: 'Sam' },
  handoff: null,
  log: [],
  page: null,
  ticket: null,
  tasks: [],
  run: 0,
  lastPass: 0,
})
export function dispatch(state, action) {
  const s = state
  const add = (patch, message, clock = s.clock) => ({
    ...s,
    ...patch,
    clock,
    log: [{ message, at: clock }, ...s.log],
  })
  const { type } = action
  switch (type) {
    case 'reset':
      return initial()
    case 'handoff': {
      const { role, target } = action
      if (
        s.handoff ||
        !Object.hasOwn(s.roles, role) ||
        s.roles[role] === target ||
        !roster.some((r) => r.name === target)
      )
        return s
      const handoff = { role, target, from: s.roles[role] }
      return add(
        { handoff },
        handoff.from + ' requested ' + role + ' handoff to ' + target,
      )
    }
    case 'accept': {
      const h = s.handoff
      if (!h) return s
      return add(
        { roles: { ...s.roles, [h.role]: h.target }, handoff: null },
        h.target + ' accepted ' + h.role + ' from ' + h.from,
      )
    }
    case 'page': {
      if (s.page && !s.page.ack) return s
      const [primary, backup] = rotation(action.hour)
      return add(
        {
          page: { primary, backup, at: s.clock, escalated: false, ack: false },
        },
        'Page sent to ' + primary.name,
      )
    }
    case 'minute': {
      const p = s.page,
        t = s.clock + 1
      if (p && !p.ack && !p.escalated && t - p.at >= 5)
        return add(
          { page: { ...p, escalated: true } },
          'Escalated once to ' + p.backup.name,
          t,
        )
      return { ...s, clock: t }
    }
    case 'ack': {
      if (!s.page || s.page.ack) return s
      const name = (s.page.escalated ? s.page.backup : s.page.primary).name
      return add(
        { page: { ...s.page, ack: true, ackAt: s.clock } },
        name + ' acknowledged after ' + (s.clock - s.page.at) + ' min',
      )
    }
    case 'deliver': {
      if (s.ticket?.delivered) return s
      const count = (s.ticket?.attempts || 0) + 1
      const ticket = {
        id: 'OPS-2841',
        attempts: count,
        delivered: !action.fail,
        receipt: action.fail ? null : 'ACK-2841-' + count,
      }
      return add(
        { ticket },
        ticket.id +
          (ticket.delivered
            ? ' delivered · ' + ticket.receipt
            : ' delivery failed'),
      )
    }
    case 'task': {
      if (
        !action.title.trim() ||
        !action.due ||
        !roster.some((r) => r.name === action.owner)
      )
        return s
      const task = {
        id: s.tasks.length + 1,
        title: action.title.trim().slice(0, 90),
        due: action.due,
        owner: action.owner,
        after: s.run,
      }
      return add(
        { tasks: [task, ...s.tasks] },
        task.owner + ' assigned ' + task.title + ' by ' + task.due,
      )
    }
    case 'run': {
      const run = s.run + (action.pass ? 1 : 0)
      return add(
        { run, lastPass: action.pass ? run : 0 },
        action.pass
          ? 'RB-07 run ' + run + ' verified'
          : 'RB-07 verification reset',
      )
    }
    case 'close': {
      const task = s.tasks.find((t) => t.id === action.id)
      if (!task || task.proof || s.lastPass <= task.after) return s
      return add(
        {
          tasks: s.tasks.map((t) =>
            t === task ? { ...t, proof: s.lastPass } : t,
          ),
        },
        task.owner + ' closed #' + task.id + ' with RB-07 run ' + s.lastPass,
      )
    }
    default:
      return s
  }
}
export const reviews = [
  ['INC-148', 'Payments', 2, 9, 13],
  ['INC-095', 'Ledger', 3, 11, 26],
  ['INC-087', 'Edge', 1, 5, 7],
  ['INC-071', 'Payments', 6, 20, 31],
  ['INC-039', 'Payments', 4, 12, 16],
  ['INC-022', 'Ledger', 4, 12, null],
  ['INC-011', 'Edge', 2, 7, 10],
].map(([id, name, ack, mitigate, restore]) => ({
  id,
  name,
  ack,
  mitigate,
  restore,
}))
export function quota(used, total) {
  if (
    !Number.isFinite(used) ||
    !Number.isFinite(total) ||
    used < 0 ||
    total <= 0
  )
    return 'Unknown'
  return used >= total
    ? 'Exhausted'
    : used >= 0.8 * total
      ? 'Warning'
      : 'Available'
}
