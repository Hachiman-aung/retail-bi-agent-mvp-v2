import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'

afterEach(() => vi.restoreAllMocks())

describe('API client', () => {
  it('serializes dashboard filters without leaking empty values', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ revenue: 1 }), { status: 200 }))
    await api.summary({ start_date: '2026-01-01', branch_id: 2, category: '' })
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/dashboard/summary?start_date=2026-01-01&branch_id=2', expect.objectContaining({ headers: { 'Content-Type': 'application/json' } }))
  })
})
