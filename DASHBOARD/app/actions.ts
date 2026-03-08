'use server'

import { createServerClient } from '@supabase/ssr'
import { cookies } from 'next/headers'
import { supabaseAdmin } from '@/lib/supabaseAdmin'
import { revalidatePath, unstable_noStore as noStore } from 'next/cache'

const ALLOWED_TABLES = [
  'kol_profiles',
  'leaderboard_daily',
  'leaderboard_weekly',
  'leaderboard_monthly',
  'trades',
] as const

function validateTable(table: string): void {
  if (!(ALLOWED_TABLES as readonly string[]).includes(table)) {
    throw new Error('Invalid table')
  }
}

async function requireAuth(): Promise<void> {
  const cookieStore = await cookies()
  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    {
      cookies: {
        getAll() {
          return cookieStore.getAll()
        },
      },
    }
  )
  const { data: { user } } = await supabase.auth.getUser()
  if (!user) {
    throw new Error('Unauthorized')
  }
}

export async function fetchData(table: string) {
  validateTable(table)
  noStore()
  let query = supabaseAdmin.from(table).select('*')

  if (table === 'trades') {
    query = query.order('timestamp', { ascending: false })
  }

  const { data, error } = await query
  if (error) {
    console.error(`Error fetching ${table}:`, error)
    throw new Error('Failed to fetch data')
  }

  if (table.startsWith('leaderboard') && data) {
    // Sort in memory: Day DESC, Rank ASC
    return data.sort((a: any, b: any) => {
      const timeA = new Date(a.scrape_time).setHours(0, 0, 0, 0)
      const timeB = new Date(b.scrape_time).setHours(0, 0, 0, 0)

      if (timeA !== timeB) {
        return timeB - timeA // Latest date first
      }
      return a.rank - b.rank // Lowest rank first
    })
  }

  return data
}

export async function getRecentTrades(minutes: number) {
  const timeAgo = new Date(Date.now() - minutes * 60 * 1000).toISOString()
  const { data, error } = await supabaseAdmin
    .from('trades')
    .select('*')
    .gte('timestamp', timeAgo)
    .eq('spl_direction', 'Buy')
    .order('timestamp', { ascending: false })

  if (error) {
    console.error(`Error fetching recent trades:`, error)
    throw new Error('Failed to fetch recent trades')
  }
  return data
}

export async function getAllTrades() {
  const { data, error } = await supabaseAdmin
    .from('trades')
    .select('*')
    .eq('spl_direction', 'Buy')
    .order('timestamp', { ascending: false })
    .limit(1000)

  if (error) {
    console.error(`Error fetching all trades:`, error)
    throw new Error('Failed to fetch trades')
  }
  return data
}

export async function getLeaderboard(type: 'daily' | 'weekly' | 'monthly') {
  const tableMap: Record<string, string> = {
    daily: 'leaderboard_daily',
    weekly: 'leaderboard_weekly',
    monthly: 'leaderboard_monthly',
  }
  return fetchData(tableMap[type])
}

export async function getKolFarmerScores(): Promise<Record<string, { score: number; evidence: any[]; scannedAt: string | null }>> {
  noStore()
  const { data, error } = await supabaseAdmin
    .from('kol_profiles')
    .select('wallet, farmer_risk_score, farmer_evidence, farmer_scanned_at')

  if (error) {
    console.error('Error fetching farmer scores:', error)
    return {}
  }

  const scoreMap: Record<string, { score: number; evidence: any[]; scannedAt: string | null }> = {}
  for (const row of data || []) {
    scoreMap[row.wallet] = {
      score: row.farmer_risk_score ?? 0,
      evidence: row.farmer_evidence ?? [],
      scannedAt: row.farmer_scanned_at,
    }
  }
  return scoreMap
}

export async function createRecord(table: string, record: any) {
  await requireAuth()
  validateTable(table)
  const { error } = await supabaseAdmin.from(table).insert(record)
  if (error) {
    console.error(`Error creating in ${table}:`, error)
    throw new Error('Failed to create record')
  }
  revalidatePath('/database')
}

export async function updateRecord(table: string, match: any, updates: any) {
  await requireAuth()
  validateTable(table)
  const { error } = await supabaseAdmin.from(table).update(updates).match(match)
  if (error) {
    console.error(`Error updating in ${table}:`, error)
    throw new Error('Failed to update record')
  }
  revalidatePath('/database')
}

export async function deleteRecord(table: string, match: any) {
  await requireAuth()
  validateTable(table)
  const { error } = await supabaseAdmin.from(table).delete().match(match)
  if (error) {
    console.error(`Error deleting in ${table}:`, error)
    throw new Error('Failed to delete record')
  }
  revalidatePath('/database')
}
