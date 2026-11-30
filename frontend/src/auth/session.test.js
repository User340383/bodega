import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { clearSession, readAccessCode, readRecentDrafts, rememberDraft, writeAccessCode } from './session'

const CODE_KEY = 'bodega.accessCode'
const RECENT_KEY = 'bodega.recentDrafts'

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

describe('access code', () => {
  it('writing an empty code removes the stored code', () => {
    writeAccessCode('local-development-code-123')
    expect(readAccessCode()).toBe('local-development-code-123')
    writeAccessCode('')
    expect(sessionStorage.getItem(CODE_KEY)).toBeNull()
    expect(readAccessCode()).toBe('')
  })
})

describe('recent drafts stored data', () => {
  it('returns an empty list for invalid JSON', () => {
    sessionStorage.setItem(RECENT_KEY, 'not json')
    expect(readRecentDrafts()).toEqual([])
  })

  it('returns an empty list for valid JSON that is not a list', () => {
    sessionStorage.setItem(RECENT_KEY, '{"submissionId":"10000000-0000-4000-8000-000000000003"}')
    expect(readRecentDrafts()).toEqual([])
  })
})

describe('rememberDraft', () => {
  it('ignores a missing draft or a draft without a submission ID', () => {
    rememberDraft(undefined)
    rememberDraft(null)
    rememberDraft({})
    rememberDraft({ saleDate: '2026-04-30', status: 'NEEDS_VERIFICATION' })
    expect(sessionStorage.getItem(RECENT_KEY)).toBeNull()
  })

  it('stores the ID as a string and empty strings for missing fields', () => {
    rememberDraft({ submissionId: 7 })
    expect(readRecentDrafts()).toEqual([
      { submissionId: '7', saleDate: '', status: '', inputType: '', capturedAt: expect.any(String) },
    ])
  })
})

describe('when sessionStorage is unavailable', () => {
  it('reads return empty values and writes do nothing when sessionStorage does not exist', () => {
    vi.stubGlobal('sessionStorage', undefined)
    expect(readAccessCode()).toBe('')
    expect(readRecentDrafts()).toEqual([])
    expect(() => {
      writeAccessCode('local-development-code-123')
      writeAccessCode('')
      rememberDraft({ submissionId: '10000000-0000-4000-8000-000000000003' })
      clearSession()
    }).not.toThrow()
  })

  it('nothing throws when every storage operation throws (private mode or blocked site data)', () => {
    const denied = () => { throw new DOMException('Access denied', 'SecurityError') }
    vi.stubGlobal('sessionStorage', { getItem: denied, setItem: denied, removeItem: denied })
    expect(readAccessCode()).toBe('')
    expect(readRecentDrafts()).toEqual([])
    expect(() => {
      writeAccessCode('local-development-code-123')
      writeAccessCode('')
      rememberDraft({ submissionId: '10000000-0000-4000-8000-000000000003' })
      clearSession()
    }).not.toThrow()
  })
})
