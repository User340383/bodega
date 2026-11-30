import { describe, expect, it, vi } from 'vitest'
import { renderHook } from '@testing-library/react'
import { AuthContext } from './authContext'
import { useAuth } from './useAuth'

describe('useAuth', () => {
  it('throws a clear error when used outside <AuthProvider>', () => {
    // React reports the thrown render error to console.error; keep the test output clean.
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})
    try {
      expect(() => renderHook(() => useAuth())).toThrow('useAuth must be used inside <AuthProvider>')
    } finally {
      consoleError.mockRestore()
    }
  })

  it('returns the value of the surrounding provider', () => {
    const value = { accessCode: 'code', isSignedIn: true }
    const wrapper = ({ children }) => <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
    const { result } = renderHook(() => useAuth(), { wrapper })
    expect(result.current).toBe(value)
  })
})
