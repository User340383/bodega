// Branch-coverage report for the frontend, the counterpart of backend/tests/coverage_gate.py
// (COMP 425 Milestone 5-6: "branch coverage still at least 70% on core modules").
//
//   npm run test:coverage        (vitest run --coverage, then this script)
//
// Reads coverage/coverage-summary.json from @vitest/coverage-v8. Branch coverage is reported on its
// own, never mixed with lines or statements. Every source file is core except main.jsx, which only
// mounts the app (no logic, never imported by a test); it is still listed.
// Exit code 1 when the core files together are below 70% branch coverage; each core file below 70%
// is named as "BELOW 70%". With --per-file, every core file must also reach 70% on its own.
import { readFileSync } from 'node:fs'
import process from 'node:process'

const THRESHOLD = 70
const NOT_CORE = new Map([['src/main.jsx', 'entry point that mounts the app; no logic']])
const perFile = process.argv.includes('--per-file')
const summary = JSON.parse(readFileSync(new URL('../coverage/coverage-summary.json', import.meta.url), 'utf8'))

const rows = Object.entries(summary)
  .filter(([file]) => file !== 'total')
  .map(([file, data]) => {
    const name = 'src/' + file.replace(/\\/g, '/').split('/src/').pop()
    return { name, core: !NOT_CORE.has(name), statements: data.statements, branches: data.branches }
  })
  .sort((a, b) => a.name.localeCompare(b.name))

const percent = (covered, total) => (total ? (100 * covered) / total : 100)
const core = rows.filter(row => row.core)
const coveredBranches = core.reduce((sum, row) => sum + row.branches.covered, 0)
const totalBranches = core.reduce((sum, row) => sum + row.branches.total, 0)
const coreBranchPercent = percent(coveredBranches, totalBranches)
const coreStatementPercent = percent(core.reduce((s, r) => s + r.statements.covered, 0), core.reduce((s, r) => s + r.statements.total, 0))
const below = core.filter(row => percent(row.branches.covered, row.branches.total) < THRESHOLD)

console.log(`${'file'.padEnd(42)} core  stmt%   branches  branch%`)
for (const row of rows) {
  console.log(`${row.name.padEnd(42)} ${(row.core ? 'yes' : 'no').padEnd(4)} ${row.statements.pct.toFixed(1).padStart(6)} ` +
    `${`${row.branches.covered}/${row.branches.total}`.padStart(9)} ${percent(row.branches.covered, row.branches.total).toFixed(1).padStart(8)}`)
}
console.log(`Core files: branch coverage ${coreBranchPercent.toFixed(1)}% (${coveredBranches}/${totalBranches} branches); ` +
  `statement coverage ${coreStatementPercent.toFixed(1)}%. Enforced: ${THRESHOLD}% for ` +
  `${perFile ? 'each core file and all core files together' : 'all core files together'}.`)
for (const [name, reason] of NOT_CORE) console.log(`Not core: ${name} (${reason}).`)
for (const row of below) console.log(`BELOW ${THRESHOLD}%: ${row.name} ${percent(row.branches.covered, row.branches.total).toFixed(1)}%`)
const passed = core.length > 0 && coreBranchPercent >= THRESHOLD && !(perFile && below.length)
console.log(`FRONTEND BRANCH COVERAGE GATE: ${passed ? 'PASS' : 'FAIL'}`)
process.exit(passed ? 0 : 1)
