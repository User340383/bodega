import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import DraftsPage from './DraftsPage'
import ReviewPage from './ReviewPage'
import DraftReview from '../components/DraftReview'

const auth = { request: vi.fn() }
vi.mock('../auth/useAuth', () => ({ useAuth: () => auth }))

const SID = '10000000-0000-4000-8000-000000000003'
const unavailable = { submissionId: SID, status: 'AI_UNAVAILABLE', inputType: 'TEXT', saleDate: '2026-04-30',
  createdAt: '2026-04-30T10:00:00Z', lineCount: 0 }
const detail = (overrides = {}) => ({ ...unavailable, lines: [], manualEntry: true, maskedText: 'Bread 3 1.50',
  imageUrl: null, message: 'We could not read this right now. You can type the sales below.', ...overrides })
const readable = detail({ status: 'NEEDS_VERIFICATION', manualEntry: false, message: null,
  lines: [{ lineId: 1, itemName: 'Bread', quantity: '3', unitPrice: '1.50', bands: { itemName: 'HIGH', quantity: 'HIGH', unitPrice: 'HIGH' } }] })

function at(path) {
  return render(<MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/drafts" element={<DraftsPage />} />
    <Route path="/review/:submissionId" element={<ReviewPage />} />
  </Routes></MemoryRouter>)
}

beforeEach(() => { auth.request.mockReset() })  // Block body: a returned function would run as teardown.

describe('Pending drafts (FR-216)', () => {
  it('loads drafts from the server and opens one for manual entry', async () => {
    auth.request.mockImplementation(path => {
      if (path === '/api/v1/submissions') return Promise.resolve([unavailable])
      if (path === `/api/v1/submissions/${SID}`) return Promise.resolve(detail())
      return Promise.reject(new Error(`unexpected ${path}`))
    })
    const user = userEvent.setup()
    at('/drafts')
    await user.click(await screen.findByRole('link', { name: 'Open' }))
    expect(await screen.findByText(/We could not read this right now/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Try reading/ })).not.toBeInTheDocument()
  })

  it('discards a draft and reloads the list', async () => {
    let drafts = [unavailable]
    auth.request.mockImplementation((path, options = {}) => {
      if (path === '/api/v1/submissions') return Promise.resolve(drafts)
      if (options.method === 'DELETE') { drafts = []; return Promise.resolve(null) }
      return Promise.reject(new Error(`unexpected ${path} ${JSON.stringify(options)}`))
    })
    const user = userEvent.setup()
    at('/drafts')
    await user.click(await screen.findByRole('button', { name: 'Discard draft from 2026-04-30' }))
    expect(await screen.findByText('No pending drafts.')).toBeInTheDocument()
  })
})

describe('Review page discard', () => {
  it('discards from the review page and returns to pending drafts', async () => {
    auth.request.mockImplementation((path, options = {}) => {
      if (path === `/api/v1/submissions/${SID}` && !options.method) return Promise.resolve(detail())
      if (options.method === 'DELETE') return Promise.resolve(null)
      if (path === '/api/v1/submissions') return Promise.resolve([])
      return Promise.reject(new Error(`unexpected ${path} ${JSON.stringify(options)}`))
    })
    const user = userEvent.setup()
    at(`/review/${SID}`)
    await user.click(await screen.findByRole('button', { name: 'Discard this draft' }))
    expect(await screen.findByText('No pending drafts.')).toBeInTheDocument()
  })
})

describe('Confirmation errors (400, M3 4.2)', () => {
  it('shows error.fields on the matching row and field, and clears them on edit', async () => {
    const error = Object.assign(new Error('Row 1: tick or correct this value.'), {
      status: 400, code: 'VALIDATION_ERROR', fields: { 'lines.0.quantity': 'Row 1: tick or correct this value.' } })
    const request = vi.fn().mockRejectedValue(error)
    const user = userEvent.setup()
    render(<DraftReview draft={readable} request={request} />)
    await user.click(screen.getByRole('button', { name: 'Confirm sales' }))
    const quantity = screen.getByLabelText('Row 1 Quantity')
    await waitFor(() => expect(quantity).toHaveAttribute('aria-invalid', 'true'))
    expect(screen.getAllByText('Row 1: tick or correct this value.').length).toBeGreaterThan(0)
    await user.type(quantity, '0')
    expect(screen.getByLabelText('Row 1 Quantity')).toHaveAttribute('aria-invalid', 'false')
  })
})

// Routes used by the in-app links, so a test can see where a link or redirect lands.
function routed(path, state) {
  return render(<MemoryRouter initialEntries={[state ? { pathname: path, state } : path]}><Routes>
    <Route path="/drafts" element={<DraftsPage />} />
    <Route path="/review/:submissionId" element={<ReviewPage />} />
    <Route path="/capture" element={<h1>Capture page</h1>} />
    <Route path="/history" element={<h1>History page</h1>} />
  </Routes></MemoryRouter>)
}

describe('Pending drafts: states and failures', () => {
  it('shows a load failure as an alert instead of an empty list', async () => {
    auth.request.mockRejectedValue(new Error('Could not reach Bodega.'))
    routed('/drafts')
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach Bodega.')
    expect(screen.queryByText('No pending drafts.')).not.toBeInTheDocument()
  })

  it('keeps the draft when discarding fails and says so', async () => {
    auth.request.mockImplementation((path, options = {}) => options.method === 'DELETE'
      ? Promise.reject(new Error('Server busy.')) : Promise.resolve([unavailable]))
    const user = userEvent.setup()
    routed('/drafts')
    await user.click(await screen.findByRole('button', { name: 'Discard draft from 2026-04-30' }))
    expect(await screen.findByText('Server busy. The draft was kept.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Discard draft from 2026-04-30' })).toBeEnabled()
    expect(auth.request.mock.calls.filter(([path]) => path === '/api/v1/submissions')).toHaveLength(1)  // No reload.
  })

  it('labels each draft with its input, status and row count', async () => {
    auth.request.mockResolvedValue([
      { ...unavailable, submissionId: 'a0000000-0000-4000-8000-000000000001', inputType: 'IMAGE', status: 'NEEDS_VERIFICATION', lineCount: 1 },
      { ...unavailable, submissionId: 'a0000000-0000-4000-8000-000000000002', inputType: 'TEXT', status: 'REJECTED', lineCount: 3 },
      { ...unavailable, submissionId: 'a0000000-0000-4000-8000-000000000003', inputType: 'OTHER', status: 'NEW_STATE', lineCount: 0 },
    ])
    routed('/drafts')
    expect(await screen.findByText('2026-04-30 · Photo · Needs checking · 1 row')).toBeInTheDocument()
    expect(screen.getByText('2026-04-30 · Text · Could not read · 3 rows')).toBeInTheDocument()
    expect(screen.getByText('2026-04-30 · Capture · NEW_STATE')).toBeInTheDocument()  // Unknown values shown safely.
  })

  it('opens Capture inside the app from the empty list', async () => {
    auth.request.mockResolvedValue([])
    const user = userEvent.setup()
    routed('/drafts')
    await user.click(await screen.findByRole('link', { name: 'Capture sales' }))
    expect(screen.getByRole('heading', { name: 'Capture page' })).toBeInTheDocument()
  })

  it('opens a submission by ID only when the ID is a UUID', async () => {
    auth.request.mockImplementation(path => Promise.resolve(path === '/api/v1/submissions' ? [] : detail()))
    const user = userEvent.setup()
    routed('/drafts')
    await screen.findByText('No pending drafts.')
    const field = screen.getByRole('textbox', { name: 'Submission ID' })
    await user.type(field, 'not-an-id')
    await user.click(screen.getByRole('button', { name: 'Open draft' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a submission ID like')
    await user.clear(field)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()  // Typing clears the error.
    await user.type(field, `  ${SID}  `)
    await user.click(screen.getByRole('button', { name: 'Open draft' }))
    expect(await screen.findByText(/We could not read this right now/)).toBeInTheDocument()
    expect(auth.request).toHaveBeenCalledWith(`/api/v1/submissions/${SID}`)
  })
})

describe('Review page: source, states and next steps', () => {
  it('shows the saved photo beside the draft', async () => {
    auth.request.mockResolvedValue(detail({ inputType: 'IMAGE', maskedText: null, imageUrl: 'https://storage.example/signed' }))
    routed(`/review/${SID}`)
    expect(await screen.findByRole('img', { name: 'Sales page you captured' })).toHaveAttribute('src', 'https://storage.example/signed')
    expect(screen.queryByText('Your text')).not.toBeInTheDocument()
  })

  it('shows no source panel when neither a photo nor text is kept', async () => {
    auth.request.mockResolvedValue(detail({ maskedText: null, imageUrl: null }))
    routed(`/review/${SID}`)
    expect(await screen.findByRole('heading', { name: 'Review draft' })).toBeInTheDocument()
    expect(screen.queryByText('Your photo')).not.toBeInTheDocument()
    expect(screen.queryByText('Your text')).not.toBeInTheDocument()
  })

  it('shows a load failure with a way back to pending drafts', async () => {
    auth.request.mockImplementation(path => path === '/api/v1/submissions'
      ? Promise.resolve([]) : Promise.reject(new Error('We could not find that sales log. It may have been deleted.')))
    const user = userEvent.setup()
    routed(`/review/${SID}`)
    expect(await screen.findByRole('alert')).toHaveTextContent('It may have been deleted.')
    await user.click(screen.getByRole('link', { name: 'Back to pending drafts' }))
    expect(await screen.findByText('No pending drafts.')).toBeInTheDocument()
  })

  it('uses the draft handed over by Capture without loading it again', async () => {
    routed(`/review/${SID}`, { draft: readable })
    expect(await screen.findByRole('textbox', { name: 'Row 1 Item' })).toHaveValue('Bread')
    expect(auth.request).not.toHaveBeenCalled()
  })

  it('loads from the server when the handed-over draft is for another submission', async () => {
    auth.request.mockResolvedValue(detail())
    routed(`/review/${SID}`, { draft: { ...readable, submissionId: 'a0000000-0000-4000-8000-000000000009' } })
    expect(await screen.findByText(/We could not read this right now/)).toBeInTheDocument()
    expect(auth.request).toHaveBeenCalledWith(`/api/v1/submissions/${SID}`)
  })

  it('keeps the draft when discarding fails', async () => {
    auth.request.mockImplementation((path, options = {}) => options.method === 'DELETE'
      ? Promise.reject(new Error('Server busy.')) : Promise.resolve(detail()))
    const user = userEvent.setup()
    routed(`/review/${SID}`)
    await user.click(await screen.findByRole('button', { name: 'Discard this draft' }))
    expect(await screen.findByText('Server busy. The draft was kept.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Discard this draft' })).toBeEnabled()
  })

  it('offers a retake for an unreadable photo', async () => {
    auth.request.mockResolvedValue(detail({ status: 'REJECTED', inputType: 'IMAGE', message: null, maskedText: null }))
    const user = userEvent.setup()
    routed(`/review/${SID}`)
    expect(await screen.findByText(/We could not read this photo/)).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Retake the photo' }))
    expect(screen.getByRole('heading', { name: 'Capture page' })).toBeInTheDocument()
  })

  it('after confirming, hides Discard and offers the next steps', async () => {
    auth.request.mockImplementation((path, options = {}) => options.method === 'POST'
      ? Promise.resolve({ recordIds: ['r1', 'r2'], created: true }) : Promise.resolve(readable))
    const user = userEvent.setup()
    routed(`/review/${SID}`)
    await user.click(await screen.findByRole('button', { name: 'Confirm sales' }))
    expect(await screen.findByText('Sales saved. 2 records created.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Discard this draft' })).not.toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Next steps' })).toHaveTextContent('Capture more sales')
    await user.click(screen.getByRole('link', { name: 'View history' }))
    expect(screen.getByRole('heading', { name: 'History page' })).toBeInTheDocument()
  })
})
