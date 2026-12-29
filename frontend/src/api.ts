export type Filters = {
  start_date?: string
  end_date?: string
  branch_id?: number
  category?: string
}

export type Branch = { id: number; name: string; city: string }
export type FilterOptions = { branches: Branch[]; categories: string[] }
export type Period = { start_date: string; end_date: string }
export type Summary = {
  currency: string
  revenue: number
  orders: number
  units_sold: number
  gross_profit: number | null
  average_basket_value: number | null
  products_at_reorder_risk: number
  period: Period
  previous_period: Period
  revenue_change_pct: number | null
  orders_change_pct: number | null
  units_change_pct: number | null
  data_mode: 'synthetic' | 'licensed_sample'
}
export type TrendPoint = { date: string; revenue: number; units_sold: number }
export type TopProduct = { product_id: number; sku: string; product: string; category: string; revenue: number; units_sold: number }
export type BranchPerformance = { branch_id: number; branch: string; city: string; revenue: number; orders: number; units_sold: number }
export type CategoryPerformance = { category: string; revenue: number; orders: number; units_sold: number }
export type InventoryRisk = {
  sku: string
  product: string
  category: string
  branch: string
  current_stock: number
  average_daily_units_sold: number
  lead_time_days: number
  reorder_point: number
  days_of_cover: number | null
  status: 'OK' | 'REORDER_SOON' | 'STOCKOUT_RISK' | 'INSUFFICIENT_DATA'
  reason: string
}
export type QualityReport = {
  mode: string
  source: string
  branches: number
  products: number
  sales_lines: number
  inventory_rows: number
  period: Period | null
  limitations: string[]
}
export type AssistantResponse = {
  answer: string
  tool_used: string | null
  result: unknown
  period: Period
  filters: Filters
  caveats: string[]
  request_id: string
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'

function queryString(filters: Filters = {}) {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== '') params.set(key, String(value))
  })
  return params.toString()
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!response.ok) {
    const raw = await response.text()
    let detail = raw
    try {
      const parsed = JSON.parse(raw) as { detail?: string | Array<{ msg?: string }> }
      detail = Array.isArray(parsed.detail) ? parsed.detail.map(item => item.msg || 'Invalid request').join('; ') : parsed.detail || raw
    } catch {
      // Keep the raw response when the server did not return JSON.
    }
    throw new Error(detail || `Request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}

export const api = {
  filters: () => request<FilterOptions>('/filters'),
  summary: (filters: Filters) => request<Summary>(`/dashboard/summary?${queryString(filters)}`),
  trend: (filters: Filters) => request<{ data: TrendPoint[] }>('/analytics/sales-trend?' + queryString(filters)),
  topProducts: (filters: Filters) => request<{ data: TopProduct[] }>('/analytics/top-products?' + queryString(filters) + '&limit=10'),
  branches: (filters: Filters) => request<{ data: BranchPerformance[] }>('/analytics/branch-performance?' + queryString(filters)),
  categories: (filters: Filters) => request<{ data: CategoryPerformance[] }>('/analytics/category-performance?' + queryString(filters)),
  inventory: (filters: Filters) => request<{ data: InventoryRisk[] }>('/inventory/risks?' + queryString(filters)),
  quality: () => request<QualityReport>('/data-quality'),
  chat: (message: string, filters: Filters) => request<AssistantResponse>('/assistant/chat', { method: 'POST', body: JSON.stringify({ message, filters }) }),
  csvUrl: (filters: Filters) => `${API_BASE}/reports/sales.csv?${queryString(filters)}`,
}
