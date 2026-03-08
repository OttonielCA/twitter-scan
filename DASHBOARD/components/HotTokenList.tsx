'use client'

import { useState, useEffect, useCallback } from 'react'
import { createClient } from '@/lib/supabaseClient'
import { getLeaderboard, getRecentTrades, getAllTrades, getKolFarmerScores } from '@/app/actions'
import { HotTokenCard } from './HotTokenCard'
import { HotToken, KolInCluster } from '@/types'
import { Button } from '@/components/ui/button'
import { Loader2, ShieldCheck, ShieldOff } from 'lucide-react'
import { cn } from '@/lib/utils'

export function HotTokenList() {
  const [tokens, setTokens] = useState<HotToken[]>([])
  const [loading, setLoading] = useState(true)
  const [live, setLive] = useState(false)
  
  // Filters - default values (no localStorage in initializer to avoid hydration mismatch)
  // timeWindow: 0 = All time, 15 = 15min, 30 = 30min, 60 = 1hr
  const [timeWindow, setTimeWindow] = useState<number>(30)
  const [minClusterSize, setMinClusterSize] = useState(2)
  const [rankThreshold, setRankThreshold] = useState(50)
  const [leaderboardType, setLeaderboardType] = useState<'daily' | 'weekly' | 'monthly'>('weekly')
  const [farmerFilterEnabled, setFarmerFilterEnabled] = useState(true)
  const [isLoaded, setIsLoaded] = useState(false)

  // Load from localStorage after mount (client-side only)
  useEffect(() => {
    if (typeof window !== 'undefined') {
      const storedTimeWindow = localStorage.getItem('hot_timeWindow')
      const storedMinClusterSize = localStorage.getItem('hot_minClusterSize')
      const storedRankThreshold = localStorage.getItem('hot_rankThreshold')
      const storedLeaderboardType = localStorage.getItem('hot_leaderboardType')

      if (storedTimeWindow) setTimeWindow(Number(storedTimeWindow))
      if (storedMinClusterSize) setMinClusterSize(Number(storedMinClusterSize))
      if (storedRankThreshold !== null) setRankThreshold(Number(storedRankThreshold))
      if (storedLeaderboardType) setLeaderboardType(storedLeaderboardType as 'daily' | 'weekly' | 'monthly')

      const storedFarmerFilter = localStorage.getItem('hot_farmerFilter')
      if (storedFarmerFilter !== null) setFarmerFilterEnabled(storedFarmerFilter === 'true')

      setIsLoaded(true)
    }
  }, [])

  // Save to localStorage when filters change
  useEffect(() => {
    if (isLoaded && typeof window !== 'undefined') {
      localStorage.setItem('hot_timeWindow', timeWindow.toString())
      localStorage.setItem('hot_minClusterSize', minClusterSize.toString())
      localStorage.setItem('hot_rankThreshold', rankThreshold.toString())
      localStorage.setItem('hot_leaderboardType', leaderboardType)
      localStorage.setItem('hot_farmerFilter', farmerFilterEnabled.toString())
    }
  }, [timeWindow, minClusterSize, rankThreshold, leaderboardType, farmerFilterEnabled, isLoaded])

  const [supabase] = useState(() => createClient())

  const fetchHotTokens = useCallback(async () => {
    try {
      setLive(true)
      // 1. Get Leaderboard + Farmer Scores
      const leaderboard = await getLeaderboard(leaderboardType)
      if (!leaderboard || leaderboard.length === 0) return

      const farmerScores = await getKolFarmerScores()

      // Filter by latest scrape_time (fetchData sorts by scrape_time desc first)
      // Since scrape_time might vary by milliseconds per row, we take all rows within 20 minutes of the latest
      const latestScrapeTime = new Date(leaderboard[0].scrape_time).getTime()
      const thresholdTime = latestScrapeTime - 20 * 60 * 1000 // 20 minutes window

      const latestSnapshot = leaderboard.filter((k: any) => new Date(k.scrape_time).getTime() > thresholdTime)

      // Filter top KOLs — enriched with farmer data
      const topKols: KolInCluster[] = latestSnapshot
        .filter((k: any) => rankThreshold === 0 || k.rank <= rankThreshold)
        .map((k: any) => {
          const farmerData = farmerScores[k.wallet] || { score: 0, evidence: [], scannedAt: null }
          const score = farmerData.score
          return {
            wallet: k.wallet,
            name: k.display_name || k.wallet,
            rank: k.rank,
            farmerRiskScore: score,
            farmerRiskLevel: (score <= 20 ? 'low' : score <= 50 ? 'medium' : 'high') as 'low' | 'medium' | 'high',
          }
        })

      // If farmer filter enabled, exclude high-risk KOLs from clusters
      const eligibleKols = farmerFilterEnabled
        ? topKols.filter(k => k.farmerRiskLevel !== 'high')
        : topKols

      const eligibleWallets = new Set(eligibleKols.map(k => k.wallet))

      // 2. Get Trades (all time or recent)
      const trades = timeWindow === 0
        ? await getAllTrades()
        : await getRecentTrades(timeWindow)
      if (!trades) return

      // 3. Process — build clusters with KolInCluster details
      const clusters: Record<string, {
        kolDetails: KolInCluster[],
        kolWallets: Set<string>,
        latestBuy: string,
        activeSince: string,
        symbol?: string,
        buyCount: number,
        ranks: number[],
        totalPnl: number
      }> = {}

      trades.forEach((trade: any) => {
        if (eligibleWallets.has(trade.wallet_address)) {
          // Use out_token_address as fallback since token_address is often NULL
          const token = trade.token_address || trade.out_token_address
          if (!token) return // Skip trades with no token address
          if (!clusters[token]) {
            clusters[token] = {
              kolDetails: [],
              kolWallets: new Set(),
              latestBuy: trade.timestamp,
              activeSince: trade.timestamp,
              symbol: trade.out_token_symbol,
              buyCount: 0,
              ranks: [],
              totalPnl: 0
            }
          }

          const cluster = clusters[token]
          const kol = eligibleKols.find(k => k.wallet === trade.wallet_address)

          if (kol && !cluster.kolWallets.has(kol.wallet)) {
            cluster.kolWallets.add(kol.wallet)
            cluster.kolDetails.push(kol)
            cluster.ranks.push(kol.rank)
          }

          if (new Date(trade.timestamp) > new Date(cluster.latestBuy)) {
            cluster.latestBuy = trade.timestamp
          }
          if (new Date(trade.timestamp) < new Date(cluster.activeSince)) {
            cluster.activeSince = trade.timestamp
          }
          cluster.buyCount++
        }
      })

      // Convert to array and filter
      const hotTokens: HotToken[] = Object.entries(clusters)
        .map(([address, data]) => ({
          address,
          symbol: data.symbol,
          clusterSize: data.kolWallets.size,
          latestBuy: data.latestBuy,
          activeSince: data.activeSince,
          kols: data.kolDetails.map(k => k.name),
          kolDetails: data.kolDetails,
          avgRank: data.ranks.length > 0 ? data.ranks.reduce((a, b) => a + b, 0) / data.ranks.length : 0,
          totalPnl: 0 // Placeholder
        }))
        .filter(t => t.clusterSize >= minClusterSize)
        .sort((a, b) => {
            // Sort by Cluster Size DESC
            if (b.clusterSize !== a.clusterSize) return b.clusterSize - a.clusterSize
            // Then Recency
            return new Date(b.latestBuy).getTime() - new Date(a.latestBuy).getTime()
        })

      setTokens(hotTokens)
    } catch (error) {
      console.error(error)
    } finally {
      setLoading(false)
      setTimeout(() => setLive(false), 1000)
    }
  }, [timeWindow, minClusterSize, rankThreshold, leaderboardType, farmerFilterEnabled])

  useEffect(() => {
    fetchHotTokens()

    const channel = supabase
      .channel('trades-changes')
      .on('postgres_changes', 
        { event: 'INSERT', schema: 'public', table: 'trades', filter: 'spl_direction=eq.Buy' }, 
        () => {
          console.log('New trade detected, refreshing...')
          fetchHotTokens()
        }
      )
      .subscribe()

    return () => {
      supabase.removeChannel(channel)
    }
  }, [fetchHotTokens, supabase])

  return (
    <div className="space-y-6">
      {/* Filters */}
      <div className="flex flex-wrap gap-4 items-center bg-white p-4 rounded-lg border shadow-sm">
        <div className="flex items-center gap-2">
            <label htmlFor="filter-time-window" className="text-sm font-medium">Time Window:</label>
            <select
              id="filter-time-window"
              className="h-9 w-[120px] rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              value={timeWindow}
              onChange={(e) => setTimeWindow(Number(e.target.value))}
            >
                <option value="15">15 min</option>
                <option value="30">30 min</option>
                <option value="60">1 Hour</option>
                <option value="0">All Time</option>
            </select>
        </div>

        <div className="flex items-center gap-2">
            <label htmlFor="filter-min-cluster" className="text-sm font-medium">Min Cluster:</label>
            <select
              id="filter-min-cluster"
              className="h-9 w-[80px] rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              value={minClusterSize}
              onChange={(e) => setMinClusterSize(Number(e.target.value))}
            >
                <option value="2">2+</option>
                <option value="3">3+</option>
                <option value="4">4+</option>
            </select>
        </div>

        <div className="flex items-center gap-2">
            <label htmlFor="filter-rank-top" className="text-sm font-medium">Rank Top:</label>
            <select
              id="filter-rank-top"
              className="h-9 w-[100px] rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              value={rankThreshold}
              onChange={(e) => setRankThreshold(Number(e.target.value))}
            >
                <option value="20">Top 20</option>
                <option value="50">Top 50</option>
                <option value="100">Top 100</option>
                <option value="0">All</option>
            </select>
        </div>
        
        <div className="flex items-center gap-2">
             <span className="text-sm font-medium">Leaderboard:</span>
             <div className="flex bg-gray-100 rounded-md p-1">
                <Button 
                    variant={leaderboardType === 'daily' ? 'default' : 'ghost'} 
                    size="sm" 
                    onClick={() => setLeaderboardType('daily')}
                    className="h-7 text-xs"
                >
                    Daily
                </Button>
                <Button 
                    variant={leaderboardType === 'weekly' ? 'default' : 'ghost'} 
                    size="sm" 
                    onClick={() => setLeaderboardType('weekly')}
                    className="h-7 text-xs"
                >
                    Weekly
                </Button>
                <Button 
                    variant={leaderboardType === 'monthly' ? 'default' : 'ghost'} 
                    size="sm" 
                    onClick={() => setLeaderboardType('monthly')}
                    className="h-7 text-xs"
                >
                    Monthly
                </Button>
             </div>
        </div>

        <div className="flex items-center gap-2">
             <span className="text-sm font-medium">Farmer Filter:</span>
             <button
                onClick={() => setFarmerFilterEnabled(!farmerFilterEnabled)}
                className={cn(
                  "relative inline-flex h-6 w-11 items-center rounded-full transition-colors",
                  farmerFilterEnabled ? "bg-green-500" : "bg-gray-300"
                )}
                title={farmerFilterEnabled ? "High-risk KOLs excluded" : "All KOLs shown"}
             >
                <span
                  className={cn(
                    "inline-block h-4 w-4 transform rounded-full bg-white transition-transform",
                    farmerFilterEnabled ? "translate-x-6" : "translate-x-1"
                  )}
                />
             </button>
             {farmerFilterEnabled ? (
                <ShieldCheck className="h-4 w-4 text-green-500" />
             ) : (
                <ShieldOff className="h-4 w-4 text-gray-400" />
             )}
        </div>

        <div className="ml-auto flex items-center gap-3">
             {live && <span className="flex h-3 w-3 rounded-full bg-green-500 animate-pulse" />}
             <span className="text-xs text-muted-foreground">{live ? 'Updating...' : 'Live'}</span>
        </div>
      </div>

      {/* Grid */}
      {loading ? (
        <div className="flex justify-center py-20">
            <Loader2 className="h-8 w-8 animate-spin text-gray-400" />
        </div>
      ) : tokens.length === 0 ? (
        <div className="text-center py-20 text-muted-foreground">
            <p className="text-lg">No active clusters right now — monitoring live 🚀</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {tokens.map(token => (
                <HotTokenCard key={token.address} token={token} />
            ))}
        </div>
      )}
    </div>
  )
}
