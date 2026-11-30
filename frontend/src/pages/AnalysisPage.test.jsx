import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router'
import App from '../App'

// Integration: /analysis through the real App, AuthProvider, RequireAuth and API client; only the
// network (fetch) is replaced. The component tests cover ResultsDashboard on its own.
const CODE = 'local-development-code-123'

// Exactly what GET /api/v1/analysis returns: amounts are JSON numbers (M3 4.2).
const ANALYSIS = `{"asOf":"2026-04-30","historyStart":"2026-04-03","historyEnd":"2026-04-30","loggedDays":14,
"requiredDays":7,"trendRequiredDays":14,"status":"READY","statusMessage":"Estimates and trends use the latest 14 of 14 logged sales dates.",
"quantityBasis":"Suggested quantities are sales-based planning guidance.","loggedDates":[],
"currentWindow":{"start":"2026-04-24","end":"2026-04-30","loggedDays":7},"previousWindow":{"start":"2026-04-17","end":"2026-04-23","loggedDays":7},
"estimates":[{"itemKey":"bread","itemName":"Bread","windowLoggedDays":7,"currentAverage":2.285714,"currentAverageRounded":true,
"currentAverageDisplay":"2.3","currentTotal":16,"currentDaysWithSales":7,"previousAverage":2,"previousAverageRounded":false,
"previousTotal":14,"previousDaysWithSales":7,"trend":"UP","changePercent":14.29,"suggestedQty":16,
"series":[{"date":"2026-04-30","quantity":10,"observed":true,"movingAverage":2.285714,"movingAverageRounded":true,"calendarDaysSkipped":0}]}]}`

const STANDARD_ADVICE = {
  asOf: '2026-04-30', status: 'READY', source: 'TEMPLATE', sourceLabel: 'Standard advice', groundingPassed: false,
  failedRule: 'PROVIDER_NOT_CONFIGURED', failureReason: 'AI advice is turned off, so this is standard advice. You can still use it.',
  providerCalled: true, provider: 'unavailable', omittedItems: 0,
  stockNotice: 'These numbers come only from the sales you logged. Check what you already have in stock before you buy.',
  items: [{ itemName: 'Bread', suggestedQty: 16, currentAverage: 2.285714, previousAverage: 2, trend: 'UP',
    message: 'Bread: you sold about 2.3 per logged day over your last 7 logged days (sales are rising). Consider having 16 on hand for your next 7 selling days.' }],
}

function backend(guidance) {
  return vi.fn((url, init) => {
    if (init.headers.Authorization !== `Bearer ${CODE}`) return Promise.resolve(new Response('{"detail":"Unauthorized"}', { status: 401 }))
    if (url.startsWith('/api/v1/analysis')) return Promise.resolve(new Response(ANALYSIS, { status: 200 }))
    if (url === '/api/v1/guidance') return guidance(init)
    return Promise.resolve(new Response('{"detail":"Not found"}', { status: 404 }))
  })
}

function Location() {
  return <div data-testid="location">{useLocation().pathname}</div>
}

function renderAnalysis(fetchImpl) {
  return render(<MemoryRouter initialEntries={['/analysis']}>
    <App clientOptions={{ fetchImpl, baseUrl: '' }} />
    <Location />
  </MemoryRouter>)
}

beforeEach(() => { sessionStorage.clear(); sessionStorage.setItem('bodega.accessCode', CODE) })
afterEach(() => sessionStorage.clear())

describe('Analysis page (integration)', () => {
  it('loads the analysis with the access code and shows the API figures exactly', async () => {
    const fetchImpl = backend(() => Promise.resolve(new Response('{}', { status: 500 })))
    renderAnalysis(fetchImpl)
    const card = await screen.findByRole('article', { name: 'Bread' })
    expect(screen.getByTestId('location')).toHaveTextContent('/analysis')
    expect(fetchImpl.mock.calls[0][0]).toBe('/api/v1/analysis')
    expect(within(card).getByText('Suggested stock for your next 7 selling days').nextSibling).toHaveTextContent('16')
    expect(within(card).getByText('Average sold per logged day (last 7 logged days)').nextSibling).toHaveTextContent('2.3')
    expect(within(card).getByText(/Exact average: ≈ 2.285714/)).toBeInTheDocument()
    expect(within(card).getByText(/\+14.29% against the previous 7 logged dates/)).toBeInTheDocument()
  })

  it('asks for advice for the analysed date and labels template wording as Standard advice', async () => {
    const guidance = vi.fn(() => Promise.resolve(new Response(JSON.stringify(STANDARD_ADVICE), { status: 200 })))
    const user = userEvent.setup()
    renderAnalysis(backend(guidance))
    await user.click(await screen.findByRole('button', { name: 'Get restocking advice' }))
    expect(await screen.findByText(STANDARD_ADVICE.items[0].message)).toBeInTheDocument()
    expect(JSON.parse(guidance.mock.calls[0][0].body)).toEqual({ asOf: '2026-04-30' })
    expect(screen.getByText(/Source:/).parentElement).toHaveTextContent('Source: Standard advice')
    expect(screen.getByText(STANDARD_ADVICE.failureReason)).toBeInTheDocument()
  })

  it('shows the server message when advice fails and keeps the figures on screen', async () => {
    const failure = '{"error":{"code":"SERVER_ERROR","message":"Something went wrong on our side. Please try again."}}'
    const user = userEvent.setup()
    renderAnalysis(backend(() => Promise.resolve(new Response(failure, { status: 500 }))))
    await user.click(await screen.findByRole('button', { name: 'Get restocking advice' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong on our side. Please try again.')
    expect(screen.getByRole('article', { name: 'Bread' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Get restocking advice' })).toBeEnabled()
  })

  it('sends a signed-out owner from /analysis to sign in first', async () => {
    sessionStorage.clear()
    const fetchImpl = backend(() => Promise.resolve(new Response('{}', { status: 500 })))
    renderAnalysis(fetchImpl)
    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/login'))
    expect(fetchImpl).not.toHaveBeenCalled()
  })
})
